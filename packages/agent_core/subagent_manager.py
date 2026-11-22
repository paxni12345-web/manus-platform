"""Bounded SubagentManager implementing SubagentPort for task delegation."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

import packages.agent_core.budget as _bg
import packages.agent_core.cancel_token as _ct
import packages.agent_core.prompt_builder as _pb
import packages.agent_core.runtime as _rt
import packages.agent_core.state as _st
import packages.agent_core.subagent_roles as _rl
import packages.config.feature_flags as _ff
import packages.config.limits as _lim
import packages.contracts as _c
import packages.llm as _lm
import packages.tools as _tl

DEFAULT_SUBAGENT_MAX_CONCURRENT: Final[int] = _lim.MAX_SUBAGENT_PARALLEL
_D0: Final[Decimal] = Decimal("0")
SubagentExecutionRecord = _c.SubagentOutcome


@dataclass(frozen=True, slots=True)
class SubagentRunSpec:
    """Resolved runtime parameters passed to a child subagent runner."""

    subagent_id: str
    parent_task_id: _c.TaskId
    role: _rl.SubagentRoleSpec
    instruction: str
    allowed_tools: frozenset[str]
    depth: int
    max_steps: int
    budget: _c.TaskBudget
    workspace_dir: Path | None
    system_prompt: str
    cancel_token: _ct.CancelToken


SubagentRunnerFn = Callable[[SubagentRunSpec], Coroutine[Any, Any, _c.SubagentOutcome]]


class _SubagentPrompt(_pb.PromptBuilder):
    def __init__(self, text: str) -> None:
        super().__init__()
        self._text = text

    def build_system(self, **_: Any) -> str:
        return self._text


def _derive_budget(
    sp: _rl.SubagentRoleSpec, m_steps: int | None, pb: _bg.BudgetTracker | None
) -> tuple[int, _c.TaskBudget] | None:
    st = min(m_steps or sp.default_max_steps, sp.max_steps_cap)
    usd, secs = sp.max_budget_usd, sp.max_seconds
    if pb is not None:
        r = pb.remaining()
        if r.steps <= 0 or r.usd <= _D0 or r.seconds <= 0:
            return None
        st, usd, secs = min(st, r.steps), min(usd, r.usd), min(secs, r.seconds)
    b = _c.TaskBudget(max_usd=usd, max_steps=max(1, st), max_seconds=max(1, secs))
    return st, b


class SubagentManager(_c.SubagentPort):
    """Coordinates bounded subagent runs, limits, cancellation, and cost rollup."""

    def __init__(self, **kw: Any) -> None:
        g = kw.get
        self._tid = _c.TaskId(str(g("task_id"))) if g("task_id") else _c.new_task_id()
        self._pstate, self._pbudget = g("parent_state"), g("parent_budget")
        self._ctracker, self._ctok = g("cost_tracker"), g("cancel_token")
        self._preg, self._llm = g("tool_registry"), g("llm_provider")
        self._runner: SubagentRunnerFn | None = g("runner")
        self._mode, self._flags = (
            g("mode", _c.TaskMode.deep),
            g("flags") or _ff.FeatureFlags(),
        )
        self._ws: Path | None = Path(w) if (w := g("workspace_root")) else None
        self._cfg = _rt._resolve_settings(g("settings"))
        self._depth, self._active, self._peak = int(g("current_depth", 0)), 0, 0
        self._max_depth = max(1, int(g("max_depth", _rl.MAX_SUBAGENT_DEPTH)))
        par = max(1, int(g("max_concurrent", DEFAULT_SUBAGENT_MAX_CONCURRENT)))
        self._max_par, self._sem = par, asyncio.Semaphore(par)
        self._fail_fast = bool(g("fail_on_concurrency_limit", False))
        self._tasks: dict[str, asyncio.Task[_c.SubagentOutcome]] = {}
        self._tokens: dict[str, _ct.CancelToken] = {}
        self._records: list[_c.SubagentOutcome] = []

    @property
    def active_count(self) -> int:
        return self._active

    @property
    def peak_concurrent(self) -> int:
        return self._peak

    @property
    def records(self) -> tuple[_c.SubagentOutcome, ...]:
        return tuple(self._records)

    @property
    def total_cost_usd(self) -> Decimal:
        return sum((r.cost_usd for r in self._records), _D0)

    def _finish(self, out: _c.SubagentOutcome) -> _c.SubagentOutcome:
        sid = out.subagent_id or f"sub_{_c.new_ulid()}"
        norm = out if out.subagent_id else out.model_copy(update={"subagent_id": sid})
        if norm.cost_usd > _D0:
            if self._pbudget is not None:
                self._pbudget.record(cost_usd=norm.cost_usd, steps=0)
            if self._ctracker is not None:
                self._ctracker.record_cost(str(self._tid), norm.cost_usd)
        self._records.append(norm)
        if self._pstate is not None:
            st = "completed" if norm.ok else "failed"
            dr: dict[str, Any] = dict(subagent_id=sid, role=norm.role, status=st)
            sref = _c.SubagentStateRef(**dr, summary=norm.summary[:500])
            self._pstate.subagents.append(sref)
        return norm

    def _fail(self, sid: str, role: str, msg: str) -> _c.SubagentOutcome:
        return self._finish(
            _c.SubagentOutcome(subagent_id=sid, role=role, ok=False, summary=msg)
        )

    async def _run_default_child(self, sp: SubagentRunSpec) -> _c.SubagentOutcome:
        al = sp.allowed_tools
        dt: dict[str, Any] = dict(mode=self._mode, role=sp.role.tool_role)
        dt |= dict(flags=self._flags, subagent_depth=sp.depth, explicit_allowlist=al)
        reg = self._preg.subset(al) if self._preg else _tl.build_toolset(**dt)
        llm = self._llm or _lm.MockProvider(["Subagent done."])
        rt_d: dict[str, Any] = dict(
            settings=self._cfg, mode=self._mode, llm_provider=llm
        )
        rt_d |= dict(workspace_root=sp.workspace_dir, tool_registry=reg)
        rt = _rt.AgentRuntime(**rt_d, prompt_builder=_SubagentPrompt(sp.system_prompt))
        tk_d: dict[str, Any] = dict(id=_c.new_task_id(), user_id=_c.new_user_id())
        tk_d |= dict(mode=self._mode, title=sp.role.name, budget=sp.budget)
        tk = _c.Task(**tk_d, prompt=sp.instruction, created_at=datetime.now(UTC))
        rt.cost_tracker.register_task(str(tk.id), max_usd=sp.budget.max_usd)
        ctx = await rt.build_tool_context(tk.id, user_id=tk.user_id)
        ctx.extra |= {"subagent_depth": sp.depth, "subagent_id": sp.subagent_id}
        ctx.extra["active_subagents"] = self._active
        tb = _c.TextBlock(text=sp.instruction)
        msg = _c.LLMMessage(role=_c.LLMRole.user, content=[tb])
        st0 = _st.AgentRuntimeState.from_task(tk, messages=[msg])
        lp = rt.build_loop(cancel_token=sp.cancel_token, max_steps=sp.max_steps)
        rkw_r: dict[str, Any] = dict(tool_context=ctx, cancel_token=sp.cancel_token)
        res = await lp.run(st0, **rkw_r, skip_planning=True)
        arts = list(res.deliverables) or [
            _c.FileRef.model_validate(a)
            for ev in rt.list_events(tk.id)
            if ev.type == _c.EventType.tool_result
            for a in ev.payload.get("artifacts", [])
        ]
        ok = res.status == _c.TaskStatus.done
        sm = res.summary or f"Status: {res.status.value}"
        od: dict[str, Any] = dict(subagent_id=sp.subagent_id, role=sp.role.name, ok=ok)
        od |= dict(summary=sm, artifacts=arts, steps_used=res.steps_executed)
        return _c.SubagentOutcome(**od, cost_usd=res.spent_usd)

    async def spawn(
        self,
        role: str,
        instruction: str,
        tools: list[str] | None = None,
        max_steps: int | None = None,
    ) -> _c.SubagentOutcome:
        """Spawn a bounded subagent for role/instruction and await its outcome."""
        if self._ctok is not None:
            self._ctok.raise_if_cancelled()
        sid = f"sub_{_c.new_ulid()}"
        try:
            sp = _rl.get_subagent_role(role)
            d = _rl.check_subagent_depth(self._depth, max_depth=self._max_depth)
        except (ValueError, _rl.SubagentDepthError) as exc:
            return self._fail(sid, str(role or "unknown"), str(exc))
        if self._fail_fast and self._active >= self._max_par:
            return self._fail(sid, sp.name, f"Max concurrent ({self._max_par}) hit.")
        if (pair := _derive_budget(sp, max_steps, self._pbudget)) is None:
            return self._fail(sid, sp.name, "Parent budget exhausted.")
        steps, budget = pair
        ws = _rl.resolve_role_workspace(sp, parent_workspace=self._ws, subagent_id=sid)
        cands = self._preg.names() if self._preg else None
        rk: dict[str, Any] = dict(mode=self._mode, flags=self._flags)
        rk |= dict(explicit_tools=tools, candidate_names=cands, subagent_depth=d)
        allowed = _rl.resolve_role_tools(sp, **rk)
        tok = _ct.CancelToken(sid)
        if self._ctok is not None:
            self._ctok.on_cancel(lambda r: tok.trigger(f"parent_cancelled:{r}"))
        pmt = _rl.build_subagent_prompt(sp, tools=allowed, workspace_dir=ws)
        rsp = SubagentRunSpec(
            sid, self._tid, sp, instruction, allowed, d, steps, budget, ws, pmt, tok
        )
        self._tokens[sid] = tok
        coro = self._runner(rsp) if self._runner else self._run_default_child(rsp)
        async with self._sem:
            self._active += 1
            self._peak = max(self._peak, self._active)
            self._tasks[sid] = (t := asyncio.create_task(coro))
            try:
                out = await t
            except (_ct.TaskCancelledError, asyncio.CancelledError) as exc:
                return self._fail(sid, sp.name, str(exc) or "Cancelled.")
            finally:
                self._active = max(0, self._active - 1)
                self._tasks.pop(sid, None)
                self._tokens.pop(sid, None)
        return self._finish(out)

    async def cancel_all(self, reason: str = "parent_cancelled") -> int:
        """Cancel all active child subagents and await task cleanup."""
        for tok in list(self._tokens.values()):
            tok.trigger(reason)
        tasks = [t for t in self._tasks.values() if not t.done()]
        for t in tasks:
            t.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        return len(tasks)

    def aggregate_outcomes(self) -> dict[str, Any]:
        """Return aggregated metrics, artifact paths, and summaries across spawns."""
        recs = self._records
        ok_n = sum(1 for r in recs if r.ok)
        keys = {"subagent_id", "role", "ok", "summary"}
        res: dict[str, Any] = dict(count=len(recs), succeeded=ok_n)
        res |= dict(failed=len(recs) - ok_n, total_cost_usd=self.total_cost_usd)
        res |= dict(artifacts=[a.path for r in recs for a in r.artifacts])
        res |= dict(summaries=[r.model_dump(include=keys) for r in recs])
        return res | {"total_steps": sum(r.steps_used for r in recs)}

    def split_child_budgets(self, num_children: int) -> Any:
        """Split remaining parent budget across num_children via orchestration."""
        from packages.agent_core.orchestration.budget_split import split_budget

        rem = self._pbudget.remaining_usd if self._pbudget else Decimal("1.00")
        return split_budget(max(rem, Decimal("0.01")), num_children)


__all__ = (
    "DEFAULT_SUBAGENT_MAX_CONCURRENT SubagentExecutionRecord "
    "SubagentManager SubagentRunSpec SubagentRunnerFn"
).split()
