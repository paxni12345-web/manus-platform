"""Base event envelope, canonical EventType enum (19 variants), and SSE formatting.

Callers: All event payload modules, EventEmitterPort, SSE streamer, and union parser.
Constraints: seq >= 1; events are frozen; unknown types raise UnknownEventError.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import EventId, TaskId, UtcDateTime


class EventType(StrEnum):
    """All 19 canonical task event types streamed via SSE and persisted to DB."""

    # Lifecycle (6)
    task_started = "task_started"
    task_done = "task_done"
    task_failed = "task_failed"
    task_cancelled = "task_cancelled"
    budget_warning = "budget_warning"
    error = "error"

    # Agent (4)
    thought = "thought"
    plan_updated = "plan_updated"
    subagent_started = "subagent_started"
    subagent_finished = "subagent_finished"

    # Tools & Computer (5)
    tool_call = "tool_call"
    tool_result = "tool_result"
    terminal_output = "terminal_output"
    browser_frame = "browser_frame"
    file_created = "file_created"

    # Interaction (4)
    ask_user = "ask_user"
    user_message = "user_message"
    approval_requested = "approval_requested"
    approval_resolved = "approval_resolved"

    # Phase 2 Extension Events (9; CreditLow deferred to E9)
    connector_auth_required = "connector_auth_required"
    skill_loaded = "skill_loaded"
    memory_recalled = "memory_recalled"
    schedule_fired = "schedule_fired"
    takeover_requested = "takeover_requested"
    takeover_active = "takeover_active"
    takeover_released = "takeover_released"
    wide_research_progress = "wide_research_progress"
    policy_denied = "policy_denied"


class UnknownEventError(ValueError):
    """Raised when an event payload or wire dict specifies an unrecognized EventType."""

    def __init__(self, event_type: Any) -> None:
        self.event_type = event_type
        super().__init__(f"Unknown event type: {event_type!r}")


class BaseEvent(BaseModel):
    """Immutable base envelope shared by every event in the append-only task log."""

    model_config = ConfigDict(frozen=True)

    id: EventId
    task_id: TaskId
    seq: int = Field(ge=1)
    type: EventType
    ts: UtcDateTime
    payload: BaseModel


def extract_event_type(raw: Mapping[str, Any]) -> EventType:
    """Validate and return the EventType discriminator from a raw event dictionary."""
    raw_type = raw.get("type")
    if not isinstance(raw_type, str):
        raise UnknownEventError(raw_type)
    try:
        return EventType(raw_type)
    except ValueError as exc:
        raise UnknownEventError(raw_type) from exc


def format_sse_frame(event: BaseEvent) -> str:
    """Encode an event into a canonical SSE wire frame (id, event, data)."""
    data_json = event.model_dump_json()
    return f"id: {event.seq}\nevent: {event.type.value}\ndata: {data_json}\n\n"


__all__ = [
    "BaseEvent",
    "EventType",
    "UnknownEventError",
    "extract_event_type",
    "format_sse_frame",
]
