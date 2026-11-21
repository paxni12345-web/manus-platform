"""In-process fake Google Calendar API server (freebusy, events list/create)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field


class CalendarEventIn(BaseModel):
    """Payload for creating a calendar event."""

    summary: str
    start: str
    end: str
    attendees: list[str] = Field(default_factory=list)


class FakeGCalState:
    """In-memory calendar events and busy slots."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = [
            {
                "id": "evt-1",
                "summary": "Daily Standup",
                "start": "2026-03-10T09:00:00+07:00",
                "end": "2026-03-10T09:30:00+07:00",
                "attendees": ["team@company.example"],
            }
        ]


def create_fake_gcal_app(
    state: FakeGCalState | None = None,
) -> tuple[FastAPI, FakeGCalState]:
    """Build a FastAPI fake Calendar API server."""
    st = state or FakeGCalState()
    app = FastAPI(title="FakeGCal")

    @app.get("/calendar/v3/events")
    def list_events() -> dict[str, Any]:
        return {"items": list(st.events)}

    @app.post("/calendar/v3/events")
    def create_event(ev: CalendarEventIn) -> dict[str, Any]:
        record = {"id": f"evt-{len(st.events) + 1}", **ev.model_dump()}
        st.events.append(record)
        return record

    @app.get("/calendar/v3/freeBusy")
    def free_busy() -> dict[str, Any]:
        busy = [{"start": e["start"], "end": e["end"]} for e in st.events]
        return {"busy": busy}

    return app, st
