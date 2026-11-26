"""Typed GUI agent lifecycle events for live UI streaming and deterministic replay."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated, Literal, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from packages.contracts.common import UtcDateTime, new_ulid, utc_now
from packages.contracts.gui import GuiActionSpec


class _BaseGuiEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: str = Field(default_factory=new_ulid)
    session_id: str
    step_index: int = Field(ge=0)
    timestamp: UtcDateTime = Field(default_factory=utc_now)


class GuiObserved(_BaseGuiEvent):
    """Emitted when the GUI agent captures and inspects a screen state."""

    event_type: Literal["gui.observed"] = "gui.observed"
    screen_hash: str
    ocr_preview: str = ""
    masked_screenshot_ref: str | None = None


class GuiActed(_BaseGuiEvent):
    """Emitted after executing a single GUI action."""

    event_type: Literal["gui.acted"] = "gui.acted"
    action: GuiActionSpec
    ok: bool = True
    error: str | None = None


class GuiVerified(_BaseGuiEvent):
    """Emitted after verifying an action's post-condition."""

    event_type: Literal["gui.verified"] = "gui.verified"
    status: str
    screen_changed: bool
    reason: str = ""


class GuiStuck(_BaseGuiEvent):
    """Emitted when the stuck detector triggers a replan or human takeover."""

    event_type: Literal["gui.stuck"] = "gui.stuck"
    reason: str
    recommended_strategy: str


GuiEvent: TypeAlias = Annotated[
    GuiObserved | GuiActed | GuiVerified | GuiStuck,
    Field(discriminator="event_type"),
]

_EVENT_ADAPTER: TypeAdapter[GuiEvent] = TypeAdapter(GuiEvent)


def serialize_event(event: GuiEvent) -> str:
    """Serialize a GUI event to JSON for streaming or replay logs."""
    return _EVENT_ADAPTER.dump_json(event).decode("utf-8")


def deserialize_event(raw: str) -> GuiEvent:
    """Deserialize a JSON string back into a typed GuiEvent."""
    return _EVENT_ADAPTER.validate_json(raw)


def replay_events(raw_events: Sequence[str]) -> list[GuiEvent]:
    """Replay a sequence of serialized GUI events in order."""
    return [deserialize_event(item) for item in raw_events]
