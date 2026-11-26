"""Unit tests for GuiEvent round-trip serialization and replay."""

from __future__ import annotations

from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.events import (
    GuiActed,
    GuiEvent,
    GuiObserved,
    GuiStuck,
    GuiVerified,
    deserialize_event,
    replay_events,
    serialize_event,
)


def test_events_round_trip_and_replay() -> None:
    events: list[GuiEvent] = [
        GuiObserved(
            session_id="sess-1",
            step_index=0,
            screen_hash="abc123",
            ocr_preview="Inbox",
            masked_screenshot_ref="s3://masked/0.png",
        ),
        GuiActed(
            session_id="sess-1",
            step_index=0,
            action=GuiActionSpec(kind=GuiActionKind.click, x=10, y=20),
            ok=True,
        ),
        GuiVerified(
            session_id="sess-1",
            step_index=0,
            status="succeeded",
            screen_changed=True,
        ),
        GuiStuck(
            session_id="sess-1",
            step_index=3,
            reason="screen_unchanged",
            recommended_strategy="replan",
        ),
    ]

    raw = [serialize_event(ev) for ev in events]
    assert deserialize_event(raw[0]) == events[0]
    replayed = replay_events(raw)
    assert replayed == events
