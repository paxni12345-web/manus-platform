"""Phase 2 extension domain event payloads and typed BaseEvent envelopes.

Callers: events/union.py, connectors, skills, memory, scheduler, takeover, and policy.
Constraints: Excludes CreditLow (deferred to E9); all events roundtrip via parse_event.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from packages.contracts.common import UserId, UtcDateTime
from packages.contracts.events.base import BaseEvent, EventType
from packages.contracts.memory import Citation
from packages.contracts.takeover import TakeoverReason


class ConnectorAuthRequired(BaseModel):
    """Payload emitted when a connector tool requires user OAuth re-consent."""

    connector_id: str = Field(min_length=1)
    url: str | None = None


class SkillLoaded(BaseModel):
    """Payload emitted when a progressive-disclosure skill is loaded into context."""

    name: str = Field(min_length=1)
    version: str | None = None


class MemoryRecalled(BaseModel):
    """Payload emitted when relevant memory/knowledge chunks are recalled."""

    count: int = Field(ge=0)
    citations: list[Citation] = Field(default_factory=list)


class ScheduleFired(BaseModel):
    """Payload emitted when a scheduled task or trigger fires."""

    schedule_id: str = Field(min_length=1)
    job_run_id: str | None = None


class TakeoverRequested(BaseModel):
    """Payload emitted when the agent requests human browser takeover."""

    reason: TakeoverReason
    url: str = Field(min_length=1)
    expires_at: UtcDateTime | None = None


class TakeoverActive(BaseModel):
    """Payload emitted when a human operator activates browser takeover."""

    by_user: UserId | None = None


class TakeoverReleased(BaseModel):
    """Payload emitted when browser takeover is released back to the agent."""

    by_user: UserId | None = None
    reason: str = "user_released"


class WideResearchProgress(BaseModel):
    """Payload emitted during map-reduce wide research execution."""

    done: int = Field(ge=0)
    total: int = Field(ge=0)
    failed: int = Field(default=0, ge=0)


class PolicyDenied(BaseModel):
    """Payload emitted when an organization or security policy blocks a tool call."""

    tool: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class ConnectorAuthRequiredEvent(BaseEvent):
    """Event emitted when connector authentication is required."""

    type: Literal[EventType.connector_auth_required] = EventType.connector_auth_required
    payload: ConnectorAuthRequired


class SkillLoadedEvent(BaseEvent):
    """Event emitted when a skill is loaded."""

    type: Literal[EventType.skill_loaded] = EventType.skill_loaded
    payload: SkillLoaded


class MemoryRecalledEvent(BaseEvent):
    """Event emitted when memory chunks are recalled."""

    type: Literal[EventType.memory_recalled] = EventType.memory_recalled
    payload: MemoryRecalled


class ScheduleFiredEvent(BaseEvent):
    """Event emitted when a schedule fires."""

    type: Literal[EventType.schedule_fired] = EventType.schedule_fired
    payload: ScheduleFired


class TakeoverRequestedEvent(BaseEvent):
    """Event emitted when browser takeover is requested."""

    type: Literal[EventType.takeover_requested] = EventType.takeover_requested
    payload: TakeoverRequested


class TakeoverActiveEvent(BaseEvent):
    """Event emitted when browser takeover becomes active."""

    type: Literal[EventType.takeover_active] = EventType.takeover_active
    payload: TakeoverActive


class TakeoverReleasedEvent(BaseEvent):
    """Event emitted when browser takeover is released."""

    type: Literal[EventType.takeover_released] = EventType.takeover_released
    payload: TakeoverReleased


class WideResearchProgressEvent(BaseEvent):
    """Event emitted for wide research map-reduce progress updates."""

    type: Literal[EventType.wide_research_progress] = EventType.wide_research_progress
    payload: WideResearchProgress


class PolicyDeniedEvent(BaseEvent):
    """Event emitted when a tool call is denied by policy."""

    type: Literal[EventType.policy_denied] = EventType.policy_denied
    payload: PolicyDenied


__all__ = [
    "ConnectorAuthRequired",
    "ConnectorAuthRequiredEvent",
    "MemoryRecalled",
    "MemoryRecalledEvent",
    "PolicyDenied",
    "PolicyDeniedEvent",
    "ScheduleFired",
    "ScheduleFiredEvent",
    "SkillLoaded",
    "SkillLoadedEvent",
    "TakeoverActive",
    "TakeoverActiveEvent",
    "TakeoverReleased",
    "TakeoverReleasedEvent",
    "TakeoverRequested",
    "TakeoverRequestedEvent",
    "WideResearchProgress",
    "WideResearchProgressEvent",
]
