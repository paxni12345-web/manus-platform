"""Persist user feedback and analytics signals cleanly.

Callers: apps/api/routers/feedback.py and unit tests.
Constraints: ADR-013 compliant; pure Python/Pydantic; <90 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal


@dataclass(frozen=True)
class FeedbackRecord:
    """Normalized user feedback entry for a task or message."""

    id: str
    task_id: str
    user_id: str
    rating: Literal["up", "down"]
    comment: str = ""
    tags: tuple[str, ...] = ()
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass
class FeedbackService:
    """Stores and aggregates task-level user feedback signals."""

    _records: list[FeedbackRecord] = field(default_factory=list)

    def submit(
        self,
        *,
        task_id: str,
        user_id: str,
        rating: Literal["up", "down"],
        comment: str = "",
        tags: list[str] | None = None,
    ) -> FeedbackRecord:
        """Record a thumbs-up/down feedback item."""
        rec = FeedbackRecord(
            id=f"fb-{len(self._records) + 1}",
            task_id=task_id,
            user_id=user_id,
            rating=rating,
            comment=comment.strip()[:1000],
            tags=tuple(t.strip() for t in (tags or []) if t.strip()),
        )
        self._records.append(rec)
        return rec

    def list_for_task(self, task_id: str) -> list[FeedbackRecord]:
        """Return all feedback records for `task_id`."""
        return [r for r in self._records if r.task_id == task_id]
