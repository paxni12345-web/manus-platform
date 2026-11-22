"""Episodic log tier: searchable task event history surviving compaction."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class EpisodicEvent(BaseModel):
    """Single recorded task event (who did what when)."""

    event_id: str = Field(min_length=1)
    step: int = Field(ge=0)
    actor: str = Field(min_length=1)
    action: str = Field(min_length=1)
    summary: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    tags: list[str] = Field(default_factory=list)


class EpisodicLog:
    """Append-only episodic event store with session_search."""

    def __init__(self) -> None:
        self._events: list[EpisodicEvent] = []

    def append(self, event: EpisodicEvent) -> None:
        """Append an event to the episodic log."""
        self._events.append(event)

    def all_events(self) -> list[EpisodicEvent]:
        """Return all recorded events in chronological order."""
        return list(self._events)

    def session_search(
        self,
        query: str,
        *,
        actor: str | None = None,
        limit: int = 10,
    ) -> list[EpisodicEvent]:
        """Search past events by keyword/tag/actor even after context compaction."""
        terms = [t.lower() for t in query.split() if t.strip()]
        scored: list[tuple[int, EpisodicEvent]] = []
        for ev in self._events:
            if actor is not None and ev.actor != actor:
                continue
            haystack = " ".join([ev.action, ev.summary, *ev.tags]).lower()
            if not terms:
                scored.append((1, ev))
                continue
            hits = sum(1 for term in terms if term in haystack)
            if hits > 0:
                scored.append((hits, ev))
        scored.sort(key=lambda pair: (-pair[0], -pair[1].step))
        return [ev for _, ev in scored[: max(1, limit)]]
