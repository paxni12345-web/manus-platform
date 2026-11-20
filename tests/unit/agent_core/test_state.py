"""Unit tests for packages/agent_core/state.py.

Covers: Pure deterministic apply(event) replay, duplicate/stale seq guards,
snapshot round-trips, step/spend helpers, and task/approval transitions.
"""

from __future__ import annotations

from decimal import Decimal
from functools import reduce
from typing import Any

import pytest

from packages.agent_core.state import AgentRuntimeState, apply_event
from packages.contracts.checkpoint import AgentStateSnapshot
from packages.contracts.common import (
    TaskId,
    new_approval_id,
    new_event_id,
    new_file_id,
    new_step_id,
    new_task_id,
    new_user_id,
    utc_now,
)
from packages.contracts.errors import AppError, ErrorCode, ErrorDetail
from packages.contracts.events.agent import (
    PlanUpdated,
    PlanUpdatedEvent,
    SubagentFinished,
    SubagentFinishedEvent,
    SubagentStarted,
    SubagentStartedEvent,
)
from packages.contracts.events.interaction import (
    ApprovalRequested,
    ApprovalRequestedEvent,
    ApprovalResolved,
    ApprovalResolvedEvent,
    AskUser,
    AskUserEvent,
    UserMessage,
    UserMessageEvent,
)
from packages.contracts.events.lifecycle import (
    BudgetWarning,
    BudgetWarningEvent,
    ErrorEvent,
    ErrorEventPayload,
    TaskCancelled,
    TaskCancelledEvent,
    TaskDone,
    TaskDoneEvent,
    TaskFailed,
    TaskFailedEvent,
    TaskStarted,
    TaskStartedEvent,
)
from packages.contracts.events.tools import (
    FileCreated,
    FileCreatedEvent,
    ToolCall,
    ToolCallEvent,
    ToolResultEvent,
    ToolResultPayload,
)
from packages.contracts.events.union import AnyEvent
from packages.contracts.files import FileRef
from packages.contracts.llm import LLMMessage, LLMRole, TextBlock
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.step import Step, StepStatus
from packages.contracts.task import Task, TaskBudget, TaskMode, TaskStatus
from packages.contracts.tool import RiskLevel


def _make_task(mode: TaskMode = TaskMode.fast) -> Task:
    return Task(
        id=new_task_id(),
        user_id=new_user_id(),
        title="State replay task",
        prompt="Generate a summary report",
        mode=mode,
        budget=TaskBudget(max_usd=Decimal("2.00"), max_steps=20, max_seconds=600),
        created_at=utc_now(),
    )


def _ev_meta(task_id: TaskId, seq: int) -> dict[str, Any]:
    return {"id": new_event_id(), "task_id": task_id, "seq": seq, "ts": utc_now()}


def test_from_task_and_snapshot_roundtrip() -> None:
    """from_task initializes defaults and to_snapshot/from_snapshot round-trips."""
    task = _make_task(TaskMode.deep)
    msg = LLMMessage(role=LLMRole.user, content=[TextBlock(text="hello")])
    state = AgentRuntimeState.from_task(task, messages=[msg])
    assert state.task_id == task.id
    assert state.mode == TaskMode.deep
    assert state.status == TaskStatus.queued

    step = Step(id=new_step_id(), task_id=task.id, seq=1, tool="file_write")
    updated = state.record_step(step).add_spend(Decimal("0.125"))
    assert updated.step_seq == 1
    assert updated.spent_usd == Decimal("0.125")
    assert state.step_seq == 0

    snap: AgentStateSnapshot = updated.to_snapshot()
    restored = AgentRuntimeState.from_snapshot(snap, task=task)
    assert restored.to_snapshot() == snap
    assert restored.mode == TaskMode.deep
    assert restored.budget.max_usd == Decimal("2.00")


def test_deterministic_continuous_event_replay() -> None:
    """Continuous apply(event) replay produces identical state without mutation."""
    task = _make_task()
    tid = task.id
    sid = new_step_id()
    aid = new_approval_id()
    uid = new_user_id()
    fref = FileRef(
        id=new_file_id(),
        task_id=tid,
        path="out/report.md",
        mime="text/markdown",
        size=128,
        storage_key=f"tasks/{tid}/report.md",
        is_deliverable=True,
    )
    plan = Plan(items=[TodoItem(id="1", text="Write report", status=TodoStatus.done)])
    events: list[AnyEvent] = [
        TaskStartedEvent(**_ev_meta(tid, 1), payload=TaskStarted(mode="deep")),
        PlanUpdatedEvent(**_ev_meta(tid, 2), payload=PlanUpdated(plan=plan)),
        ToolCallEvent(
            **_ev_meta(tid, 3), payload=ToolCall(step_id=sid, tool="python_exec")
        ),
        FileCreatedEvent(**_ev_meta(tid, 4), payload=FileCreated(file_ref=fref)),
        ToolResultEvent(
            **_ev_meta(tid, 5), payload=ToolResultPayload(step_id=sid, ok=True)
        ),
        AskUserEvent(
            **_ev_meta(tid, 6),
            payload=AskUser(question="Proceed?", options=["yes", "no"]),
        ),
        UserMessageEvent(**_ev_meta(tid, 7), payload=UserMessage(content="yes")),
        ApprovalRequestedEvent(
            **_ev_meta(tid, 8),
            payload=ApprovalRequested(
                approval_id=aid,
                action="deploy_site",
                risk=RiskLevel.high,
                expires_at=utc_now(),
            ),
        ),
        ApprovalResolvedEvent(
            **_ev_meta(tid, 9),
            payload=ApprovalResolved(approval_id=aid, approved=True, resolved_by=uid),
        ),
        BudgetWarningEvent(
            **_ev_meta(tid, 10),
            payload=BudgetWarning(
                pct=80, spent_usd=Decimal("1.60"), limit_usd=Decimal("2.00")
            ),
        ),
        SubagentStartedEvent(
            **_ev_meta(tid, 11),
            payload=SubagentStarted(subagent_id="sub-1", role="verifier"),
        ),
        SubagentFinishedEvent(
            **_ev_meta(tid, 12),
            payload=SubagentFinished(
                subagent_id="sub-1", role="verifier", summary="ok", ok=True
            ),
        ),
        TaskDoneEvent(
            **_ev_meta(tid, 13),
            payload=TaskDone(summary="Finished", deliverables=[fref]),
        ),
    ]

    init = AgentRuntimeState.from_task(task)
    first = reduce(lambda s, e: s.apply(e), events, init)
    second = reduce(lambda s, e: apply_event(s, e), events, init)

    assert init.status == TaskStatus.queued
    assert init.last_event_seq == 0
    assert first.model_dump() == second.model_dump()
    assert first.status == TaskStatus.done
    assert first.mode == TaskMode.deep
    assert first.last_event_seq == 13
    assert first.steps[0].status == StepStatus.completed
    assert first.artifacts == ["out/report.md"]
    assert len(first.deliverables) == 1
    assert first.budget_warnings_sent == [80]
    assert first.spent_usd == Decimal("1.60")
    assert first.has_pending_approvals() is False
    assert first.pending_ask is None
    assert first.subagents[0].status == "completed"


def test_stale_duplicate_mismatch_and_terminal_events() -> None:
    """Stale seq is a no-op; task_id mismatch and invalid spend raise AppError."""
    task = _make_task()
    tid = task.id
    state = AgentRuntimeState.from_task(task)
    started = TaskStartedEvent(**_ev_meta(tid, 2), payload=TaskStarted(mode="fast"))
    s2 = state.apply(started)

    stale = TaskCancelledEvent(**_ev_meta(tid, 2), payload=TaskCancelled(reason="dup"))
    assert s2.apply(stale).status == TaskStatus.running

    err = ErrorDetail(
        code=ErrorCode.SANDBOX_TIMEOUT, message="timed out", retryable=True
    )
    s3 = s2.apply(ErrorEvent(**_ev_meta(tid, 3), payload=ErrorEventPayload(error=err)))
    assert s3.status == TaskStatus.running
    assert s3.last_error == err

    s4 = s3.apply(TaskFailedEvent(**_ev_meta(tid, 4), payload=TaskFailed(error=err)))
    assert s4.status == TaskStatus.failed

    wrong_ev = TaskStartedEvent(
        **_ev_meta(new_task_id(), 5), payload=TaskStarted(mode="fast")
    )
    with pytest.raises(AppError) as exc_info:
        s4.apply(wrong_ev)
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR

    with pytest.raises(AppError):
        s4.add_spend(Decimal("-0.01"))
    with pytest.raises(AppError):
        s4.add_spend(0.5)  # type: ignore[arg-type]
