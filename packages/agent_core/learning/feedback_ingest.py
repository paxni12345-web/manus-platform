"""Feedback ingestion and weekly rollup aggregation for tasks and steps.

Callers: agent_core/learning/__init__.py, API feedback service.
Constraints: Uses canonical contracts.feedback.Feedback records.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from packages.contracts.feedback import Feedback, FeedbackRating


@dataclass(frozen=True, slots=True)
class RecordedFeedback:
    """Stored feedback entry with ingestion timestamp."""

    feedback: Feedback
    recorded_at: datetime


@dataclass(slots=True)
class WeeklyFeedbackSummary:
    """Aggregated weekly feedback statistics."""

    total: int = 0
    up_count: int = 0
    down_count: int = 0
    approval_rate: float = 0.0
    top_tags: list[tuple[str, int]] = field(default_factory=list)


class FeedbackIngestor:
    """In-memory feedback store and weekly rollup calculator."""

    def __init__(self) -> None:
        self._entries: list[RecordedFeedback] = []

    def ingest(
        self, feedback: Feedback, *, recorded_at: datetime | None = None
    ) -> RecordedFeedback:
        """Record a task/step Feedback submission."""
        entry = RecordedFeedback(
            feedback=feedback,
            recorded_at=(recorded_at or datetime.now(UTC)).astimezone(UTC),
        )
        self._entries.append(entry)
        return entry

    def all_entries(self) -> list[RecordedFeedback]:
        """Return all recorded feedback entries."""
        return list(self._entries)

    def weekly_summary(self, *, now: datetime | None = None) -> WeeklyFeedbackSummary:
        """Compute rollup stats over the trailing 7 days."""
        ref = (now or datetime.now(UTC)).astimezone(UTC)
        cutoff = ref - timedelta(days=7)
        recent = [e for e in self._entries if e.recorded_at >= cutoff]
        if not recent:
            return WeeklyFeedbackSummary()

        up_cnt = sum(1 for e in recent if e.feedback.rating == FeedbackRating.up)
        down_cnt = len(recent) - up_cnt
        tags: Counter[str] = Counter()
        for e in recent:
            tags.update(e.feedback.tags)

        return WeeklyFeedbackSummary(
            total=len(recent),
            up_count=up_cnt,
            down_count=down_cnt,
            approval_rate=round(up_cnt / len(recent), 4),
            top_tags=tags.most_common(5),
        )
