"""Runtime agent state model, pure event application, and snapshot conversion.

Callers: Agent loop, step_runner, checkpointer, context_builder, and unit tests.
Constraints: Pure deterministic apply(event); zero upward imports from apps.*.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, model_validator

from packages.contracts import common as _c
from packages.contracts.checkpoint import (
    AgentStateSnapshot,
    PendingAsk,
    SubagentStateRef,
)
from packages.contracts.errors import AppError, ErrorCode, ErrorDetail
from packages.contracts.events.base import EventType
from packages.contracts.events.union import AnyEvent
from packages.contracts.files import FileRef
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.plan import Plan
from packages.contracts.step import Step, StepStatus
from packages.contracts.task import Task, TaskBudget, TaskMode, TaskStatus
from packages.contracts.tool import RiskLevel

_SNAP_FIELDS: set[str] = set(AgentStateSnapshot.model_fields.keys())


class PendingApproval(BaseModel):
    """Tracked human-in-the-loop approval request held in runtime state."""

    approval_id: _c.ApprovalId
    action: str = Field(min_length=1)
    risk: RiskLevel = RiskLevel.high
    expires_at: _c.UtcDateTime | None = None
    step_id: _c.StepId | None = None
    approved: bool | None = None
    resolved_by: _c.UserId | None = None


class AgentRuntimeState(BaseModel):
    """Mutable-via-copy runtime state of an executing task with pure apply(event)."""

    task_id: _c.TaskId
    task: Task | None = None
    mode: TaskMode = TaskMode.fast
    status: TaskStatus = TaskStatus.queued
    messages: list[LLMMessage] = Field(default_factory=list)
    plan: Plan = Field(default_factory=Plan)
    step_seq: int = Field(default=0, ge=0)
    steps: list[Step] = Field(default_factory=list)
    budget: TaskBudget = Field(default_factory=TaskBudget)
    spent_usd: _c.Money = Decimal("0")
    elapsed_seconds: int = Field(default=0, ge=0)
    budget_warnings_sent: list[int] = Field(default_factory=list)
    pending_ask: PendingAsk | None = None
    pending_approvals: dict[_c.ApprovalId, PendingApproval] = Field(
        default_factory=dict
    )
    subagents: list[SubagentStateRef] = Field(default_factory=list)
    notes_summary: str = ""
    artifacts: list[str] = Field(default_factory=list)
    deliverables: list[FileRef] = Field(default_factory=list)
    last_event_seq: int = Field(default=0, ge=0)
    last_error: ErrorDetail | None = None

    @model_validator(mode="before")
    @classmethod
    def _sync_defaults(cls, data: Any) -> Any:
        if isinstance(data, dict) and isinstance((t := data.get("task")), Task):
            base = {"task_id": t.id, "mode": t.mode, "status": t.status}
            return {**base, "budget": t.budget, "spent_usd": t.spent_usd, **data}
        return data

    @classmethod
    def from_task(
        cls, task: Task, *, messages: Sequence[LLMMessage] = ()
    ) -> AgentRuntimeState:
        """Create initial AgentRuntimeState from a canonical Task contract."""
        msgs = [m.model_copy(deep=True) for m in messages]
        return cls(task_id=task.id, task=task.model_copy(deep=True), messages=msgs)

    @classmethod
    def from_snapshot(
        cls,
        snapshot: AgentStateSnapshot,
        *,
        task: Task | None = None,
        budget: TaskBudget | None = None,
        mode: TaskMode | None = None,
    ) -> AgentRuntimeState:
        """Hydrate AgentRuntimeState from a persisted AgentStateSnapshot."""
        default_b = task.budget if task else TaskBudget()
        data = snapshot.model_dump()
        data["task"] = task.model_copy(deep=True) if task else None
        data["mode"] = mode or (task.mode if task else TaskMode.fast)
        data["budget"] = (budget or default_b).model_copy(deep=True)
        return cls.model_validate(data)

    def to_snapshot(self) -> AgentStateSnapshot:
        """Convert current runtime state into a serializable AgentStateSnapshot."""
        return AgentStateSnapshot.model_validate(self.model_dump(include=_SNAP_FIELDS))

    def has_pending_approvals(self) -> bool:
        """Return True if any tracked approval request remains unresolved."""
        return any(item.approved is None for item in self.pending_approvals.values())

    def append_message(self, message: LLMMessage) -> AgentRuntimeState:
        """Return a copy with message appended to conversation history."""
        out = self.model_copy(deep=True)
        out.messages.append(message.model_copy(deep=True))
        return out

    def record_step(self, step: Step) -> AgentRuntimeState:
        """Return a copy with step inserted or updated in step history."""
        out = self.model_copy(deep=True)
        _upsert(out.steps, "id", step.id, step.model_copy(deep=True))
        out.step_seq = max(out.step_seq, step.seq)
        return out

    def add_spend(self, delta_usd: Decimal) -> AgentRuntimeState:
        """Return a copy with spent_usd incremented by non-negative Decimal."""
        raw: object = delta_usd
        if isinstance(raw, bool | float) or not isinstance(raw, Decimal) or raw < 0:
            raise AppError(ErrorCode.VALIDATION_ERROR, "delta_usd must be Decimal >= 0")
        out = self.model_copy(deep=True)
        out.spent_usd = out.spent_usd + raw
        return out

    def apply(self, event: AnyEvent) -> AgentRuntimeState:
        """Apply a canonical task event purely and return the resulting state."""
        return apply_event(self, event)


def _upsert(items: list[Any], key: str, value: Any, replacement: Any) -> None:
    idx = next((i for i, x in enumerate(items) if getattr(x, key) == value), -1)
    if idx >= 0:
        items[idx] = replacement
    else:
        items.append(replacement)


def _add_artifacts(s: AgentRuntimeState, refs: Sequence[FileRef]) -> None:
    for ref in refs:
        if ref.path not in s.artifacts:
            s.artifacts.append(ref.path)


def _apply_step_or_interaction(s: AgentRuntimeState, et: EventType, p: Any) -> None:
    if et == EventType.tool_call and not any(x.id == p.step_id for x in s.steps):
        s.step_seq += 1
        d = {"id": p.step_id, "task_id": s.task_id, "seq": s.step_seq, "tool": p.tool}
        d.update(args=dict(p.args_preview), status=StepStatus.running)
        s.steps.append(Step.model_validate(d))
    elif et == EventType.tool_result:
        st = StepStatus.completed if p.ok else StepStatus.failed
        idx = next((i for i, x in enumerate(s.steps) if x.id == p.step_id), -1)
        if idx >= 0:
            s.steps[idx] = s.steps[idx].model_copy(update={"status": st})
        _add_artifacts(s, p.artifacts)
    elif et == EventType.file_created:
        _add_artifacts(s, [p.file_ref])
        if p.file_ref.is_deliverable and all(
            d.path != p.file_ref.path for d in s.deliverables
        ):
            s.deliverables.append(p.file_ref.model_copy(deep=True))
    elif et == EventType.ask_user:
        s.status = TaskStatus.waiting_user
        q, opts, ft = p.question, list(p.options), p.allow_free_text
        s.pending_ask = PendingAsk(question=q, options=opts, allow_free_text=ft)
    elif et == EventType.user_message:
        s.pending_ask = None
        if s.status == TaskStatus.waiting_user:
            s.status = TaskStatus.running
        blk = TextBlock(text=p.content)
        s.messages.append(LLMMessage(role=LLMRole.user, content=[blk]))
    elif et == EventType.approval_requested:
        s.status = TaskStatus.waiting_user
        q, opts = f"Approval required: {p.action}", ["approve", "deny"]
        aid, act, exp = p.approval_id, p.action, p.expires_at
        s.pending_ask = PendingAsk(
            question=q, options=opts, allow_free_text=False, approval_id=aid
        )
        s.pending_approvals[aid] = PendingApproval(
            approval_id=aid, action=act, risk=p.risk, expires_at=exp
        )
    elif et == EventType.approval_resolved:
        if (ex := s.pending_approvals.get(p.approval_id)) is not None:
            upd = {"approved": p.approved, "resolved_by": p.resolved_by}
            s.pending_approvals[p.approval_id] = ex.model_copy(update=upd)
        if s.pending_ask and s.pending_ask.approval_id == p.approval_id:
            s.pending_ask = None
        if s.status == TaskStatus.waiting_user and not s.has_pending_approvals():
            s.status = TaskStatus.running


def apply_event(state: AgentRuntimeState, event: AnyEvent) -> AgentRuntimeState:
    """Purely apply an event to AgentRuntimeState, preserving deterministic replay."""
    if event.task_id != state.task_id:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Event task_id mismatch")
    if event.seq <= state.last_event_seq:
        return state.model_copy(deep=True)
    ns = state.model_copy(deep=True)
    ns.last_event_seq = event.seq
    p: Any = event.payload
    et = event.type
    if et == EventType.task_started:
        ns.status = TaskStatus.running
        if p.mode in {m.value for m in TaskMode}:
            ns.mode = TaskMode(p.mode)
    elif et == EventType.task_done:
        ns.status, ns.pending_ask = TaskStatus.done, None
        ns.deliverables = [d.model_copy(deep=True) for d in p.deliverables]
        _add_artifacts(ns, p.deliverables)
    elif et in {EventType.task_failed, EventType.error}:
        if et == EventType.task_failed:
            ns.status = TaskStatus.failed
        ns.last_error = p.error.model_copy(deep=True)
    elif et == EventType.task_cancelled:
        ns.status, ns.pending_ask = TaskStatus.cancelled, None
    elif et == EventType.budget_warning:
        if p.pct not in ns.budget_warnings_sent:
            ns.budget_warnings_sent.append(p.pct)
        ns.spent_usd = max(ns.spent_usd, p.spent_usd)
    elif et == EventType.plan_updated:
        ns.plan = p.plan.model_copy(deep=True)
    elif et in {EventType.subagent_started, EventType.subagent_finished}:
        st = "running"
        if et == EventType.subagent_finished:
            st = "completed" if p.ok else "failed"
        sid, sum_txt = p.subagent_id, getattr(p, "summary", None)
        ref = SubagentStateRef(subagent_id=sid, role=p.role, status=st, summary=sum_txt)
        _upsert(ns.subagents, "subagent_id", sid, ref)
    else:
        _apply_step_or_interaction(ns, et, p)
    return ns


AgentState = AgentRuntimeState
__all__ = ["AgentRuntimeState", "AgentState", "PendingApproval", "apply_event"]
