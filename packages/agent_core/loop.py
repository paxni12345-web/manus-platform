"""Iterative ReAct AgentLoop coordinating plan, step, reflection, and state.

Callers: AgentRuntime (packages/agent_core/runtime.py), worker tasks, and tests.
Constraints: Enforces state transitions, BudgetTracker, CancelToken; <250 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import packages.agent_core.budget as _bm
import packages.contracts.events.interaction as _evi
import packages.contracts.events.lifecycle as _evl
import packages.observability.cost_tracker as _oc
from packages.agent_core.cancel_token import CancelToken, TaskCancelledError
from packages.agent_core.checkpointer import Checkpointer
from packages.agent_core.idempotency import StepRepoPort
from packages.agent_core.loop_detector import LoopResolutionAction
from packages.agent_core.planner import Planner, resolve_user_goal
from packages.agent_core.reflector import Reflector
from packages.agent_core.state import AgentRuntimeState
from packages.agent_core.state_machine import TaskRepoPort, TaskStateMachine
from packages.agent_core.step_runner import StepOutcome, StepRunner
from packages.contracts.checkpoint import PendingAsk
from packages.contracts.errors import AppError, ErrorCode, ErrorDetail
from packages.contracts.events.base import EventType
from packages.contracts.files import FileRef
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.task import TaskStatus
from packages.contracts.tool import EventEmitterPort
from packages.tools.base import ToolContext


@dataclass(frozen=True, slots=True)
class LoopResult:
    """Terminal or paused outcome of running AgentLoop on a task."""

    state: AgentRuntimeState
    status: TaskStatus
    summary: str = ""
    deliverables: tuple[FileRef, ...] = ()
    assumptions: tuple[str, ...] = ()
    steps_executed: int = 0
    spent_usd: Decimal = Decimal("0")
    paused_reason: str | None = None
    error: ErrorDetail | None = None


def _fail_info(
    exc: Exception,
) -> tuple[TaskStatus, str, ErrorDetail | None, tuple[EventType, dict[str, Any]]]:
    if isinstance(exc, TaskCancelledError):
        pl = exc.to_payload().model_dump(mode="json")
        ev = (EventType.task_cancelled, pl)
        return TaskStatus.cancelled, f"Cancelled: {exc.reason}", None, ev
    bgt = isinstance(exc, (_bm.BudgetExceededError, _oc.BudgetExceededError))
    c_app = exc.code if isinstance(exc, AppError) else ErrorCode.INTERNAL_ERROR
    code = ErrorCode.QUOTA_EXCEEDED if bgt else c_app
    err = ErrorDetail(code=code, message=str(exc) or type(exc).__name__)
    pl = _evl.TaskFailed(error=err).model_dump(mode="json")
    return TaskStatus.failed, err.message, err, (EventType.task_failed, pl)


class AgentLoop:
    """Iterative ReAct loop orchestrating planning, steps, reflection, checkpoints."""

    def __init__(self, *, step_runner: StepRunner, **deps: Any) -> None:
        g = deps.get
        self.step_runner = step_runner
        self.planner: Planner | None = g("planner")
        self.reflector: Reflector | None = (
            deps["reflector"] if "reflector" in deps else Reflector()
        )
        self.checkpointer: Checkpointer | None = g("checkpointer")
        self.budget: _bm.BudgetTracker | None = g("budget")
        self.cancel_token: CancelToken | None = g("cancel_token")
        self.emitter: EventEmitterPort | None = g("emitter") or step_runner.emitter
        self.task_repo: TaskRepoPort | None = g("task_repo")
        self.step_repo: StepRepoPort | None = g("step_repo") or step_runner.step_repo
        self.max_steps: int | None = g("max_steps")

    def _reflect(self, st: AgentRuntimeState, out: StepOutcome) -> AgentRuntimeState:
        det = out.loop_detected
        if det and det.detected and det.guidance:
            blk = TextBlock(text=det.guidance)
            st = st.append_message(LLMMessage(role=LLMRole.user, content=[blk]))
        if self.reflector is None or out.dispatch_outcome is None:
            return st
        for it in out.dispatch_outcome.items:
            r = it.tool_result
            ok = r.ok if r is not None else (not it.block.is_error)
            code = str(r.error.code) if (r and r.error) else "TOOL_ERROR"
            msg = r.error.message if (r and r.error) else str(it.block.content)
            kw: dict[str, Any] = {
                "step_seq": st.step_seq,
                "tool": it.tool_name,
                "ok": ok,
            }
            dec = self.reflector.reflect(st, error_code=code, error_message=msg, **kw)
            if dec.updated_plan is not None:
                st = st.model_copy(update={"plan": dec.updated_plan})
            if dec.should_reflect and (rm := dec.to_message()):
                st = st.append_message(rm)
        return st

    async def _finalize(
        self,
        st: AgentRuntimeState,
        sm: TaskStateMachine,
        status: TaskStatus,
        *,
        out: StepOutcome | None = None,
        summary: str = "",
        reason: str | None = None,
        err: ErrorDetail | None = None,
        ev: tuple[EventType, dict[str, Any]] | None = None,
    ) -> LoopResult:
        if sm.can_transition_to(status):
            await sm.transition(status, task_repo=self.task_repo)
        upd: dict[str, Any] = {"status": status, **({"last_error": err} if err else {})}
        st = st.model_copy(update=upd)
        if ev and self.emitter:
            await self.emitter.emit(st.task_id, ev[0], ev[1])
        if self.checkpointer:
            await self.checkpointer.save(st)
        return LoopResult(
            state=st,
            status=status,
            summary=summary or (out.summary if out else ""),
            deliverables=out.deliverables if out else (),
            assumptions=out.assumptions if out else (),
            steps_executed=st.step_seq,
            spent_usd=st.spent_usd,
            paused_reason=reason,
            error=err,
        )

    async def _handle_step(
        self, out: StepOutcome, sm: TaskStateMachine, ctx: ToolContext | None
    ) -> tuple[AgentRuntimeState, LoopResult | None]:
        st, det, w = out.state, out.loop_detected, TaskStatus.waiting_user
        ask_act = det and det.detected and det.action == LoopResolutionAction.ask_user
        if ask_act and not out.paused:
            q = (det.guidance if det else None) or "Loop detected; clarify."
            st = st.model_copy(update={"pending_ask": PendingAsk(question=q)})
            pl = _evi.AskUser(question=q).model_dump(mode="json")
            return st, await self._finalize(
                st, sm, w, summary=q, reason="ask_user", ev=(EventType.ask_user, pl)
            )
        if out.paused:
            return st, await self._finalize(st, sm, w, out=out, reason=out.pause_reason)
        if out.finished:
            by_tool = (
                ctx is not None
                and ctx.event_emitter is not None
                and any(c.name == "finish" for c in out.tool_calls)
            )
            ev: tuple[EventType, dict[str, Any]] | None = None
            if not by_tool:
                pl = _evl.TaskDone(
                    summary=out.summary or "Done.",
                    deliverables=list(out.deliverables),
                    assumptions=list(out.assumptions),
                ).model_dump(mode="json")
                ev = (EventType.task_done, pl)
            return st, await self._finalize(st, sm, TaskStatus.done, out=out, ev=ev)
        st = self._reflect(st, out)
        if self.checkpointer:
            await self.checkpointer.save(st)
        return st, None

    async def run(
        self,
        state: AgentRuntimeState,
        *,
        tool_context: ToolContext | None = None,
        budget: _bm.BudgetTracker | None = None,
        cancel_token: CancelToken | None = None,
        state_machine: TaskStateMachine | None = None,
        skip_planning: bool = False,
        moderate: bool = False,
    ) -> LoopResult:
        """Run iterative ReAct loop until completion, pause, cancel, or fail."""
        if moderate:
            from packages.agent_core.safety.moderation import (
                ModerationDecision,
                moderate_task_request,
            )

            mod = moderate_task_request(resolve_user_goal(state))
            if mod.decision == ModerationDecision.deny:
                raise PermissionError(mod.message)
        bgt = (
            budget
            or self.budget
            or _bm.BudgetTracker.from_task_budget(
                state.budget,
                spent_usd=state.spent_usd,
                steps_used=state.step_seq,
                elapsed_seconds=state.elapsed_seconds,
                emitted_warnings=state.budget_warnings_sent,
            )
        )
        bgt.start_timer()
        tok = cancel_token or self.cancel_token
        sm = state_machine or TaskStateMachine(state.task_id, status=state.status)
        try:
            if sm.status in (TaskStatus.queued, TaskStatus.waiting_user):
                await sm.start(task_repo=self.task_repo)
            upd = {"status": TaskStatus.running, "pending_ask": None}
            state = state.model_copy(update=upd)
            if self.emitter:
                pv = resolve_user_goal(state)[:120]
                pl = _evl.TaskStarted(
                    mode=state.mode.value, prompt_preview=pv
                ).model_dump(mode="json")
                await self.emitter.emit(state.task_id, EventType.task_started, pl)
            if not state.plan.items and self.planner and not skip_planning:
                plan = await self.planner.create_plan(state)
                state = state.model_copy(update={"plan": plan})
            lim = self.max_steps if self.max_steps is not None else bgt.budget.max_steps
            while True:
                if tok:
                    if self.task_repo is not None:
                        await tok.check_db(self.task_repo)
                    tok.raise_if_cancelled()
                bgt.sync_elapsed()
                if state.step_seq >= lim:
                    raise _bm.BudgetExceededError(
                        (_bm.BudgetDimension.steps,), bgt.status()
                    )
                bgt.raise_if_exceeded()
                out = await self.step_runner.run_step(
                    state,
                    tool_context=tool_context,
                    budget=bgt,
                    cancel_token=tok,
                    step_repo=self.step_repo,
                )
                state, done = await self._handle_step(out, sm, tool_context)
                if done is not None:
                    return done
        except Exception as exc:
            st_end, summary, err, ev_end = _fail_info(exc)
            return await self._finalize(
                state, sm, st_end, summary=summary, err=err, ev=ev_end
            )


__all__ = ["AgentLoop", "LoopResult"]
