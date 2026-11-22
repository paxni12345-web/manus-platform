"""Daily and weekly notification digest aggregator.

Callers: Scheduler digest job and notification_worker.
Constraints: Returns None when there are no completed tasks or activity to report.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any


@dataclass(frozen=True, slots=True)
class DigestSummary:
    """Aggregated summary payload for weekly_digest notifications."""

    user_id: str
    completed_tasks: int
    failed_tasks: int
    total_spent_usd: Decimal
    highlights: list[str]


def build_digest(
    *, user_id: str, task_records: list[dict[str, Any]]
) -> DigestSummary | None:
    """Aggregate task records into a DigestSummary, or None if empty."""
    if not task_records:
        return None
    completed = sum(1 for t in task_records if t.get("status") == "completed")
    failed = sum(1 for t in task_records if t.get("status") == "failed")
    spent = sum(
        (Decimal(str(t.get("spent_usd", "0"))) for t in task_records),
        Decimal("0"),
    )
    highlights = [str(t["title"]) for t in task_records[:5] if t.get("title")]
    return DigestSummary(
        user_id=user_id,
        completed_tasks=completed,
        failed_tasks=failed,
        total_spent_usd=spent,
        highlights=highlights,
    )


__all__ = ["DigestSummary", "build_digest"]
