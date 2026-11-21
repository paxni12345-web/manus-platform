"""Google Calendar API Pydantic schemas and normalizers.

Callers: GoogleCalendarClient and GoogleCalendarConnector tool handlers.
Constraints: Pure data models and normalizers; no network I/O.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class CalendarEvent(BaseModel):
    """Normalized Google Calendar event."""

    id: str
    summary: str = ""
    description: str = ""
    location: str = ""
    start: str = ""
    end: str = ""
    status: str = ""
    html_link: str = ""
    attendees: list[str] = Field(default_factory=list)


class BusyInterval(BaseModel):
    """Busy time interval returned by Google Calendar freebusy query."""

    start: str
    end: str


def _extract_event_time(raw_time: Any) -> str:
    if not isinstance(raw_time, dict):
        return ""
    return str(raw_time.get("dateTime") or raw_time.get("date") or "")


def normalize_event(raw: dict[str, Any]) -> CalendarEvent:
    """Normalize a raw Google Calendar event payload into CalendarEvent."""
    attendees_raw = raw.get("attendees")
    attendees = (
        [
            str(a.get("email", ""))
            for a in attendees_raw
            if isinstance(a, dict) and a.get("email")
        ]
        if isinstance(attendees_raw, list)
        else []
    )
    return CalendarEvent(
        id=str(raw.get("id", "")),
        summary=str(raw.get("summary", "")),
        description=str(raw.get("description", "")),
        location=str(raw.get("location", "")),
        start=_extract_event_time(raw.get("start")),
        end=_extract_event_time(raw.get("end")),
        status=str(raw.get("status", "")),
        html_link=str(raw.get("htmlLink", "")),
        attendees=attendees,
    )


def normalize_busy_intervals(
    raw: dict[str, Any], calendar_id: str = "primary"
) -> list[BusyInterval]:
    """Extract busy intervals for a calendar from a freeBusy response."""
    calendars = raw.get("calendars")
    if not isinstance(calendars, dict):
        return []
    cal_data = calendars.get(calendar_id)
    if not isinstance(cal_data, dict):
        return []
    busy_raw = cal_data.get("busy")
    if not isinstance(busy_raw, list):
        return []
    return [
        BusyInterval(start=str(b.get("start", "")), end=str(b.get("end", "")))
        for b in busy_raw
        if isinstance(b, dict)
    ]


__all__ = [
    "BusyInterval",
    "CalendarEvent",
    "normalize_busy_intervals",
    "normalize_event",
]
