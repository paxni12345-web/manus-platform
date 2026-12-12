"""AgentRuntime dependency injection container and top-level run_task entrypoint.

Callers: apps/worker, apps/cli, scripts/replay_task.py, and unit/integration tests.
Constraints: Wires llm, tools, sandbox, context, repos, checkpointer; <250 LOC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, TypeAlias

import httpx

import packages.agent_core.budget as _bg
import packages.agent_core.cancel_token as _ct
import packages.agent_core.checkpointer as _ck
import packages.agent_core.context_builder as _cb
import packages.agent_core.error_recovery as _er
import packages.agent_core.event_emitter as _ee
import packages.agent_core.idempotency as _id
import packages.agent_core.loop as _lp
import packages.agent_core.loop_detector as _ld
import packages.agent_core.modes as _md
import packages.agent_core.plan_store as _ps
import packages.agent_core.planner as _pl
import packages.agent_core.prompt_builder as _pb
import packages.agent_core.reflector as _rf
import packages.agent_core.state as _st
import packages.agent_core.state_machine as _sm
import packages.agent_core.step_runner as _sr
import packages.agent_core.tool_dispatcher as _td
import packages.contracts.common as _cc
import packages.llm as _lm
import packages.sandbox as _sx
import packages.tools as _tl
from packages.agent_core.verify.finish_gate import FinishGate, FinishGateDecision
from packages.config.settings import DatabaseSettings, Settings, get_settings
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.task import Task, TaskBudget, TaskMode, TaskStatus
from packages.contracts.tool import FinishValidation
from packages.contracts.verify import AcceptanceCriteria, Verdict
from packages.observability.cost_tracker import CostTracker
from packages.sandbox.toolserver.app import create_toolserver_app
from packages.sandbox.toolserver.config import ToolServerConfig
from packages.security.approval_policy import ApprovalSettings

_SR = "context_builder idempotency emitter step_repo stream".split()
_LP = "planner reflector checkpointer emitter task_repo step_repo".split()
_ALIASES = ("mock", "replay", "anthropic", "gemini", "openai-compat")
_B: TypeAlias = _bg.BudgetTracker | None
_C: TypeAlias = _ct.CancelToken | None
_St: TypeAlias = _st.AgentRuntimeState
_Ctx: TypeAlias = _tl.ToolContext
_Lp: TypeAlias = _lp.LoopResult


def _resolve_settings(settings: Settings | None = None) -> Settings:
    if settings is not None:
        return settings
    try:
        return get_settings()
    except Exception:
        dsn = "postgresql+asyncpg://manus:manus@localhost:5432/manus"
        return Settings(app_env="test", db=DatabaseSettings(url=dsn))


def _build_client(p: _lm.LLMProvider, cfg: Settings, ct: CostTracker) -> _lm.LLMClient:
    reg = _lm.ProviderRegistry(register_builtins=False)
    for a in (getattr(p, "name", "mock"), *_ALIASES):
        reg.register_instance(a, p, override=True)
    return _lm.LLMClient(registry=reg, settings=cfg, cost_tracker=ct, apply_cache=False)


class AgentRuntime:
    """Dependency injection container assembling and running the full AgentLoop."""

    def __init__(self, *, settings: Settings | None = None, **deps: Any) -> None:
        g, cfg = deps.get, _resolve_settings(settings)
        self.settings, m = cfg, g("mode", TaskMode.fast)
        self.mode, self.stream = m, bool(g("stream", False))
        wdir: Path | None = Path(r) if (r := g("workspace_root")) else None
        if wdir:
            wdir.mkdir(parents=True, exist_ok=True)
        self.workspace_root = wdir
        er: _ee.InMemoryEventRepo = g("event_repo") or _ee.InMemoryEventRepo()
        em = g("emitter") or _ee.EventEmitter(event_repo=er)
        ct: CostTracker = g("cost_tracker") or CostTracker()
        self.event_repo, self.emitter, self.cost_tracker = er, em, ct
        self.task_repo: _sm.TaskRepoPort | None = g("task_repo")
        self.step_repo: _id.StepRepoPort | None = g("step_repo")
        lp: _lm.LLMProvider = g("llm_provider") or _lm.MockProvider(["Done."])
        lc: Any = g("llm_client") or _build_client(lp, cfg, ct)
        sbx: _sx.SandboxProvider = g("sandbox_provider") or _sx.FakeProvider(cfg)
        self.llm_provider, self.llm_client, self.sandbox_provider = lp, lc, sbx
        sm_k: dict[str, Any] = {"provider": sbx, "settings": cfg, "wait_ready": False}
        self.sandbox_manager = g("sandbox_manager") or _sx.SandboxManager(**sm_k)
        reg = g("tool_registry") or _tl.build_toolset(mode=m, flags=cfg.features)
        ex = g("tool_executor") or _tl.ToolExecutor(reg, event_emitter=em)
        app = g("approval_settings") or ApprovalSettings(auto_approve_medium=True)
        td_d = _td.ToolDispatcher(reg, executor=ex, emitter=em, approval_settings=app)
        self.tool_registry, self.tool_dispatcher = reg, g("tool_dispatcher") or td_d
        pb = g("prompt_builder") or _pb.PromptBuilder()
        ps = g("plan_store") or _ps.PlanStore(workspace_root=wdir, emitter=em)
        self.prompt_builder, self.plan_store = pb, ps
        cb = _cb.ContextBuilder(prompt_builder=pb, workspace_root=wdir)
        pl = _pl.Planner(llm_client=lc, plan_store=ps, prompt_builder=pb)
        self.context_builder, self.planner = (
            g("context_builder") or cb,
            g("planner") or pl,
        )
        self.reflector = g("reflector") or _rf.Reflector(prompt_builder=pb)
        ck_r = _ck.InMemoryCheckpointRepo()
        self.checkpointer = g("checkpointer") or _ck.Checkpointer(repo=ck_r)
        self.idempotency = g("idempotency") or _id.StepIdempotencyStore()
        _ports = ("memory_port", "schedule_port", "email_sender", "policy_engine")
        self._extra_ports: dict[str, Any] = {
            k: val for k in _ports if (val := g(k)) is not None
        }
        fg = g("finish_gate")
        self.finish_gate: FinishGate | None = (
            fg
            if fg is not None
            else (FinishGate() if cfg.features.is_enabled("ext2_verify") else None)
        )

    @classmethod
    def from_settings(cls, settings: Settings | None = None, **kw: Any) -> AgentRuntime:
        """Construct an AgentRuntime wired from application Settings."""
        return cls(settings=_resolve_settings(settings), **kw)

    def swap_llm_provider(self, provider: _lm.LLMProvider) -> AgentRuntime:
        """Replace active LLMProvider and rebuild LLMClient and Planner."""
        self.llm_provider = provider
        self.llm_client = _build_client(provider, self.settings, self.cost_tracker)
        lc, ps, pb = self.llm_client, self.plan_store, self.prompt_builder
        self.planner = _pl.Planner(llm_client=lc, plan_store=ps, prompt_builder=pb)
        return self

    def swap_sandbox_provider(self, provider: _sx.SandboxProvider) -> AgentRuntime:
        """Replace active SandboxProvider and rebuild SandboxManager."""
        self.sandbox_provider, cfg, sm = provider, self.settings, _sx.SandboxManager
        self.sandbox_manager = sm(provider=provider, settings=cfg, wait_ready=False)
        return self

    async def build_tool_context(
        self, task_id: _cc.TaskId | str, *, user_id: _cc.UserId | str | None = None
    ) -> _tl.ToolContext:
        """Create a ToolContext bound to a local or provider-managed sandbox."""
        tid = _cc.TaskId(str(task_id))
        sid = self.idempotency.step_id_for(task_id, 1, "init", {})
        wdir = self.workspace_root
        if wdir is None and isinstance(self.sandbox_provider, _sx.FakeProvider):
            sbx = await self.sandbox_manager.get_or_create(str(tid))
            wdir = self.sandbox_provider.get_workdir(str(sbx.id))
        binding = _tl.SandboxBinding.from_manager(self.sandbox_manager, tid)
        if wdir is not None:
            wdir.mkdir(parents=True, exist_ok=True)
            tsc = ToolServerConfig(workspace_root=wdir, auth_token="")
            tx = httpx.ASGITransport(app=create_toolserver_app(tsc))
            cli = _sx.ToolServerClient("http://toolserver.local", transport=tx)
            binding = _tl.SandboxBinding.from_client(cli, tid, workspace_dir=wdir)
        uid = _cc.UserId(str(user_id)) if user_id else None
        kw: dict[str, Any] = {"user_id": uid, "workspace_dir": wdir, "sandbox": binding}
        kw["event_emitter"] = self.emitter
        kw["extra"] = dict(self._extra_ports)
        return _tl.ToolContext(task_id=tid, step_id=sid, **kw)

    def build_step_runner(
        self, *, budget: _B = None, cancel_token: _C = None
    ) -> _sr.StepRunner:
        """Construct a StepRunner bound to this runtime's services."""
        kw: dict[str, Any] = {k: getattr(self, k) for k in _SR}
        kw.update(loop_detector=_ld.LoopDetector(), budget=budget)
        kw.update(error_recovery=_er.ErrorRecoveryManager(), cancel_token=cancel_token)
        lc, td = self.llm_client, self.tool_dispatcher
        return _sr.StepRunner(llm_client=lc, tool_dispatcher=td, **kw)

    def build_loop(
        self,
        *,
        budget: _B = None,
        cancel_token: _C = None,
        max_steps: int | None = None,
    ) -> _lp.AgentLoop:
        """Construct an AgentLoop bound to this runtime's services."""
        sr = self.build_step_runner(budget=budget, cancel_token=cancel_token)
        kw: dict[str, Any] = {k: getattr(self, k) for k in _LP}
        kw.update(budget=budget, cancel_token=cancel_token, max_steps=max_steps)
        return _lp.AgentLoop(step_runner=sr, **kw)

    def list_events(
        self, task_id: _cc.TaskId | str | None = None
    ) -> list[SimpleNamespace]:
        """Return emitted events recorded in the in-memory event repository."""
        t = None if task_id is None else str(task_id)
        return [e for e in self.event_repo.events if t is None or str(e.task_id) == t]

    def evaluate_finish_gate(
        self,
        finish_validation: FinishValidation,
        *,
        criteria: AcceptanceCriteria | None = None,
        verdict: Verdict | None = None,
        repair_rounds_used: int = 0,
        max_repair_rounds: int = 2,
    ) -> FinishGateDecision:
        """Evaluate FinishGate using runtime feature flags."""
        gate = self.finish_gate or FinishGate()
        return gate.evaluate(
            self.settings.features,
            finish_validation,
            criteria=criteria,
            verdict=verdict,
            repair_rounds_used=repair_rounds_used,
            max_repair_rounds=max_repair_rounds,
        )

    async def _exec(
        self, st: _St, ctx: _Ctx, tok: _C, skip: bool, max_steps: int | None = None
    ) -> _Lp:
        lp = self.build_loop(cancel_token=tok, max_steps=max_steps)
        res = await lp.run(st, tool_context=ctx, cancel_token=tok, skip_planning=skip)
        if self.finish_gate is not None and res.status == TaskStatus.done:
            fv = FinishValidation(ok=True, deliverables=list(res.deliverables))
            self.evaluate_finish_gate(fv)
        return res

    async def run_task(
        self,
        prompt_or_task: str | Task,
        *,
        mode: TaskMode | None = None,
        budget: TaskBudget | None = None,
        task_id: _cc.TaskId | str | None = None,
        user_id: _cc.UserId | str | None = None,
        cancel_token: _C = None,
        skip_planning: bool = False,
        max_steps: int | None = None,
    ) -> _lp.LoopResult:
        """Execute a task from start to terminal/paused state via AgentLoop."""
        eff, task = mode or self.mode, prompt_or_task
        if not isinstance(task, Task):
            tid = _cc.TaskId(str(task_id)) if task_id else _cc.new_task_id()
            uid = _cc.UserId(str(user_id)) if user_id else _cc.new_user_id()
            t = task.strip()[:80] or "Task"
            b = _md.resolve_task_budget(eff, override=budget)
            d: dict[str, Any] = {"id": tid, "user_id": uid, "title": t, "mode": eff}
            d.update(prompt=task, budget=b, created_at=datetime.now(UTC))
            task = Task.model_validate(d)
        self.cost_tracker.register_task(str(task.id), max_usd=task.budget.max_usd)
        ctx = await self.build_tool_context(task.id, user_id=task.user_id)
        st = _st.AgentRuntimeState.from_task(task)
        return await self._exec(st, ctx, cancel_token, skip_planning, max_steps)

    async def resume_task(
        self,
        task_id: _cc.TaskId | str,
        *,
        user_reply: str | None = None,
        cancel_token: _C = None,
        skip_planning: bool = True,
    ) -> _lp.LoopResult:
        """Restore latest checkpoint, inject optional reply, and resume loop."""
        tid = _cc.TaskId(str(task_id))
        if (state := await self.checkpointer.restore_state(tid)) is None:
            raise LookupError(f"No checkpoint found for task_id={tid!r}")
        if user_reply and user_reply.strip():
            blk = TextBlock(text=user_reply.strip())
            state = state.append_message(LLMMessage(role=LLMRole.user, content=[blk]))
        ctx = await self.build_tool_context(tid)
        if user_reply is not None:
            ctx.extra = {**ctx.extra, "user_reply": user_reply}
        return await self._exec(state, ctx, cancel_token, skip_planning)


async def run_task(
    prompt_or_task: str | Task, *, runtime: AgentRuntime | None = None, **kw: Any
) -> _lp.LoopResult:
    """Convenience entrypoint running a task on the provided or default AgentRuntime."""
    rt = runtime or AgentRuntime.from_settings()
    return await rt.run_task(prompt_or_task, **kw)


__all__ = ["AgentRuntime", "run_task"]
