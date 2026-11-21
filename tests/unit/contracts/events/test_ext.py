"""Unit tests for Phase 2 extension events and union parse_event round-trips.

Target: packages/contracts/events/ext.py.
"""

from __future__ import annotations

from packages.contracts.common import new_event_id, new_task_id, new_user_id, utc_now
from packages.contracts.events.base import BaseEvent, EventType
from packages.contracts.events.ext import (
    ConnectorAuthRequired,
    ConnectorAuthRequiredEvent,
    MemoryRecalled,
    MemoryRecalledEvent,
    PolicyDenied,
    PolicyDeniedEvent,
    ScheduleFired,
    ScheduleFiredEvent,
    SkillLoaded,
    SkillLoadedEvent,
    TakeoverActive,
    TakeoverActiveEvent,
    TakeoverReleased,
    TakeoverReleasedEvent,
    TakeoverRequested,
    TakeoverRequestedEvent,
    WideResearchProgress,
    WideResearchProgressEvent,
)
from packages.contracts.events.union import parse_event
from packages.contracts.memory import Citation
from packages.contracts.takeover import TakeoverReason


def test_all_nine_ext_events_roundtrip_via_parse_event() -> None:
    """Every Phase 2 extension event serializes and deserializes through parse_event."""
    tid = new_task_id()
    uid = new_user_id()
    ts = utc_now()

    events: list[BaseEvent] = [
        ConnectorAuthRequiredEvent(
            id=new_event_id(),
            task_id=tid,
            seq=1,
            ts=ts,
            payload=ConnectorAuthRequired(
                connector_id="gmail", url="https://accounts.google.com/auth"
            ),
        ),
        SkillLoadedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=2,
            ts=ts,
            payload=SkillLoaded(name="thai-pdf-report", version="1.0.0"),
        ),
        MemoryRecalledEvent(
            id=new_event_id(),
            task_id=tid,
            seq=3,
            ts=ts,
            payload=MemoryRecalled(
                count=1,
                citations=[Citation(source_id="doc-1", title="Policy", page=2)],
            ),
        ),
        ScheduleFiredEvent(
            id=new_event_id(),
            task_id=tid,
            seq=4,
            ts=ts,
            payload=ScheduleFired(schedule_id="sched-1", job_run_id="run-1"),
        ),
        TakeoverRequestedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=5,
            ts=ts,
            payload=TakeoverRequested(
                reason=TakeoverReason.login,
                url="https://example.com/login",
                expires_at=ts,
            ),
        ),
        TakeoverActiveEvent(
            id=new_event_id(),
            task_id=tid,
            seq=6,
            ts=ts,
            payload=TakeoverActive(by_user=uid),
        ),
        TakeoverReleasedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=7,
            ts=ts,
            payload=TakeoverReleased(by_user=uid),
        ),
        WideResearchProgressEvent(
            id=new_event_id(),
            task_id=tid,
            seq=8,
            ts=ts,
            payload=WideResearchProgress(done=3, total=10, failed=1),
        ),
        PolicyDeniedEvent(
            id=new_event_id(),
            task_id=tid,
            seq=9,
            ts=ts,
            payload=PolicyDenied(tool="shell_exec", reason="Denied by OrgPolicy"),
        ),
    ]

    expected_types = {
        EventType.connector_auth_required,
        EventType.skill_loaded,
        EventType.memory_recalled,
        EventType.schedule_fired,
        EventType.takeover_requested,
        EventType.takeover_active,
        EventType.takeover_released,
        EventType.wide_research_progress,
        EventType.policy_denied,
    }
    assert {ev.type for ev in events} == expected_types

    for ev in events:
        parsed = parse_event(ev.model_dump_json())
        assert parsed == ev
