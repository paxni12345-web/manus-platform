"""Agent reasoning, plan update, and subagent delegation event payloads.

Callers: agent_core loop/planner/subagent_manager, events/union.py, and UI stream.
Constraints: Thought requires delta or full; PlanUpdated carries validated Plan.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from packages.contracts.events.base import BaseEvent, EventType
from packages.contracts.plan import Plan


class Thought(BaseModel):
    """Streaming or complete agent reasoning text payload."""

    delta: str | None = None
    full: str | None = None

    @model_validator(mode="after")
    def _validate_non_empty_content(self) -> Thought:
        if self.delta is None and self.full is None:
            raise ValueError("Thought requires at least one of 'delta' or 'full'")
        return self


def accumulate_thoughts(chunks: Sequence[Thought]) -> str:
    """Concatenate streaming Thought deltas (or latest full text) into one string."""
    parts: list[str] = []
    for chunk in chunks:
        if chunk.full is not None:
            parts = [chunk.full]
        elif chunk.delta is not None:
            parts.append(chunk.delta)
    return "".join(parts)


class PlanUpdated(BaseModel):
    """Payload carrying the full updated task plan."""

    plan: Plan


class SubagentStarted(BaseModel):
    """Payload emitted when a bounded child subagent is spawned."""

    subagent_id: str = Field(min_length=1)
    role: str = Field(min_length=1)
    instruction: str = ""


class SubagentFinished(BaseModel):
    """Payload emitted when a child subagent completes and reports back."""

    subagent_id: str = Field(min_length=1)
    role: str = Field(min_length=1)
    summary: str
    ok: bool = True


class ThoughtEvent(BaseEvent):
    """Agent event carrying a streaming delta or full thought."""

    type: Literal[EventType.thought] = EventType.thought
    payload: Thought


class PlanUpdatedEvent(BaseEvent):
    """Agent event carrying an updated task Plan."""

    type: Literal[EventType.plan_updated] = EventType.plan_updated
    payload: PlanUpdated


class SubagentStartedEvent(BaseEvent):
    """Agent event emitted when a subagent begins execution."""

    type: Literal[EventType.subagent_started] = EventType.subagent_started
    payload: SubagentStarted


class SubagentFinishedEvent(BaseEvent):
    """Agent event emitted when a subagent completes execution."""

    type: Literal[EventType.subagent_finished] = EventType.subagent_finished
    payload: SubagentFinished


__all__ = [
    "PlanUpdated",
    "PlanUpdatedEvent",
    "SubagentFinished",
    "SubagentFinishedEvent",
    "SubagentStarted",
    "SubagentStartedEvent",
    "Thought",
    "ThoughtEvent",
    "accumulate_thoughts",
]
