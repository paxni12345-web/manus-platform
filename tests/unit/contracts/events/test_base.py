"""Unit tests for BaseEvent, all 19 EventType variants, and SSE frame encoding.

Target: packages/contracts/events/base.py.
Constraints: Enforces seq >= 1, immutability, and UnknownEventError on bad types.
"""

from __future__ import annotations

import pytest
from pydantic import BaseModel, ValidationError

from packages.contracts.common import new_event_id, new_task_id, utc_now
from packages.contracts.events.base import (
    BaseEvent,
    EventType,
    UnknownEventError,
    extract_event_type,
    format_sse_frame,
)


class _DummyPayload(BaseModel):
    ok: bool = True


def test_event_type_has_all_19_variants() -> None:
    """EventType enum defines all 19 base + 9 Phase 2 extension event types."""
    assert len(EventType) == 28
    expected = {
        "task_started",
        "task_done",
        "task_failed",
        "task_cancelled",
        "budget_warning",
        "error",
        "thought",
        "plan_updated",
        "subagent_started",
        "subagent_finished",
        "tool_call",
        "tool_result",
        "terminal_output",
        "browser_frame",
        "file_created",
        "ask_user",
        "user_message",
        "approval_requested",
        "approval_resolved",
        "connector_auth_required",
        "skill_loaded",
        "memory_recalled",
        "schedule_fired",
        "takeover_requested",
        "takeover_active",
        "takeover_released",
        "wide_research_progress",
        "policy_denied",
    }
    assert {e.value for e in EventType} == expected


def test_base_event_seq_validation_and_sse_formatting() -> None:
    """BaseEvent enforces seq >= 1, frozen immutability, and SSE frame output."""
    with pytest.raises(ValidationError):
        BaseEvent(
            id=new_event_id(),
            task_id=new_task_id(),
            seq=0,
            type=EventType.task_started,
            ts=utc_now(),
            payload=_DummyPayload(),
        )

    evt = BaseEvent(
        id=new_event_id(),
        task_id=new_task_id(),
        seq=7,
        type=EventType.task_started,
        ts=utc_now(),
        payload=_DummyPayload(),
    )
    with pytest.raises(ValidationError):
        evt.seq = 8

    frame = format_sse_frame(evt)
    assert frame.startswith("id: 7\nevent: task_started\ndata: ")
    assert frame.endswith("\n\n")


@pytest.mark.parametrize(
    "bad_raw",
    [{}, {"type": None}, {"type": 123}, {"type": "nonexistent_event"}],
)
def test_extract_event_type_raises_unknown_event_error(
    bad_raw: dict[str, object],
) -> None:
    """extract_event_type rejects missing, non-string, and unrecognized event types."""
    with pytest.raises(UnknownEventError):
        extract_event_type(bad_raw)
