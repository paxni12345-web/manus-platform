"""Unit tests for AnyEvent discriminated union and parse_event dispatcher.

Target: packages/contracts/events/union.py.
Constraints: Parses all 19 EventType fixtures; rejects unknown event types.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from packages.contracts.common import (
    new_approval_id,
    new_event_id,
    new_file_id,
    new_message_id,
    new_step_id,
    new_task_id,
    new_user_id,
    utc_now,
)
from packages.contracts.errors import ErrorCode, ErrorDetail
from packages.contracts.events.agent import (
    PlanUpdated,
    PlanUpdatedEvent,
    SubagentFinished,
    SubagentFinishedEvent,
    SubagentStarted,
    SubagentStartedEvent,
    Thought,
    ThoughtEvent,
)
from packages.contracts.events.base import BaseEvent, EventType, UnknownEventError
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
    BrowserFrame,
    BrowserFrameEvent,
    FileCreated,
    FileCreatedEvent,
    TerminalOutput,
    TerminalOutputEvent,
    ToolCall,
    ToolCallEvent,
    ToolResultEvent,
    ToolResultPayload,
)
from packages.contracts.events.union import parse_event
from packages.contracts.files import FileRef
from packages.contracts.plan import Plan
from packages.contracts.tool import RiskLevel


def _build_all_19_event_fixtures() -> list[BaseEvent]:
    tid = new_task_id()
    sid = new_step_id()
    uid = new_user_id()
    aid = new_approval_id()
    ts = utc_now()
    fref = FileRef(
        id=new_file_id(),
        task_id=tid,
        path="out.txt",
        mime="text/plain",
        size=12,
        storage_key="tasks/1/out.txt",
        is_deliverable=True,
    )
    err = ErrorDetail(code=ErrorCode.INTERNAL_ERROR, message="Boom")

    return [
        TaskStartedEvent(
            id=new_event_id(), task_id=tid, seq=1, ts=ts, payload=TaskStarted()
        ),
        TaskDoneEvent(
            id=new_event_id(),
            task_id=tid,
            seq=2,
            ts=ts,
            payload=TaskDone(summary="Done", deliverables=[fref]),
        ),
        TaskFailedEvent(
            id=new_event_id(), task_id=tid, seq=3, ts=ts, payload=TaskFailed(error=err)
        ),
        TaskCancelledEvent(
            id=new_event_id(), task_id=tid, seq=4, ts=ts, payload=TaskCancelled()
        ),
        BudgetWarningEvent(
            id=new_event_id(),
            task_id=tid,
            seq=5,
            ts=ts,
            payload=BudgetWarning(
                pct=95, spent_usd=Decimal("0.95"), limit_usd=Decimal("1.00")
            ),
        ),
        ErrorEvent(
            id=new_event_id(),
            task_id=tid,
            seq=6,
            ts=ts,
            payload=ErrorEventPayload(error=err),
        ),
        ThoughtEvent(
            id=new_event_id(),
            task_id=tid,
            seq=7,
            ts=ts,
            payload=Thought(delta="Thinking"),
        ),
        PlanUpdatedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=8,
            ts=ts,
            payload=PlanUpdated(plan=Plan()),
        ),
        SubagentStartedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=9,
            ts=ts,
            payload=SubagentStarted(subagent_id="sa_1", role="coder"),
        ),
        SubagentFinishedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=10,
            ts=ts,
            payload=SubagentFinished(subagent_id="sa_1", role="coder", summary="Done"),
        ),
        ToolCallEvent(
            id=new_event_id(),
            task_id=tid,
            seq=11,
            ts=ts,
            payload=ToolCall(step_id=sid, tool="file_read"),
        ),
        ToolResultEvent(
            id=new_event_id(),
            task_id=tid,
            seq=12,
            ts=ts,
            payload=ToolResultPayload(step_id=sid, ok=True, output_preview="ok"),
        ),
        TerminalOutputEvent(
            id=new_event_id(),
            task_id=tid,
            seq=13,
            ts=ts,
            payload=TerminalOutput(session_id="pty-1", chunk="ok\n"),
        ),
        BrowserFrameEvent(
            id=new_event_id(),
            task_id=tid,
            seq=14,
            ts=ts,
            payload=BrowserFrame(image_ref="img/1.jpg", url="https://example.com"),
        ),
        FileCreatedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=15,
            ts=ts,
            payload=FileCreated(file_ref=fref),
        ),
        AskUserEvent(
            id=new_event_id(),
            task_id=tid,
            seq=16,
            ts=ts,
            payload=AskUser(question="Proceed?"),
        ),
        UserMessageEvent(
            id=new_event_id(),
            task_id=tid,
            seq=17,
            ts=ts,
            payload=UserMessage(message_id=new_message_id(), content="Go"),
        ),
        ApprovalRequestedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=18,
            ts=ts,
            payload=ApprovalRequested(
                approval_id=aid,
                action="deploy_site",
                risk=RiskLevel.high,
                expires_at=ts,
            ),
        ),
        ApprovalResolvedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=19,
            ts=ts,
            payload=ApprovalResolved(approval_id=aid, approved=True, resolved_by=uid),
        ),
    ]


def test_parse_event_handles_all_19_event_types_from_dict_and_json() -> None:
    """parse_event returns exact typed event instances for all 19 EventType variants."""
    fixtures = _build_all_19_event_fixtures()
    assert len(fixtures) == 19

    parsed_types: set[EventType] = set()
    for fixture in fixtures:
        from_dict = parse_event(fixture.model_dump(mode="json"))
        from_json = parse_event(fixture.model_dump_json())
        assert from_dict == fixture
        assert from_json == fixture
        assert type(from_dict) is type(fixture)
        parsed_types.add(from_dict.type)

    assert len(parsed_types) == 19
    assert parsed_types.issubset(set(EventType))


def test_parse_event_raises_unknown_event_error_and_validates_fields() -> None:
    """parse_event raises UnknownEventError on bad type and ValidationError on body."""
    with pytest.raises(UnknownEventError):
        parse_event({"type": "mystery_event", "seq": 1})
    with pytest.raises(UnknownEventError):
        parse_event({"seq": 1})
    with pytest.raises(UnknownEventError):
        parse_event("[]")

    with pytest.raises(ValidationError):
        parse_event(
            {
                "id": str(new_event_id()),
                "task_id": str(new_task_id()),
                "seq": 0,
                "type": "task_started",
                "ts": utc_now().isoformat(),
                "payload": {},
            }
        )
