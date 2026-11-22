"""Unit tests for packages/agent_core/learning/feedback_ingest.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.agent_core.learning.feedback_ingest import FeedbackIngestor
from packages.contracts.common import new_task_id
from packages.contracts.feedback import Feedback, FeedbackRating


def test_feedback_ingest_records_and_rolls_up_weekly() -> None:
    ingestor = FeedbackIngestor()
    now = datetime(2026, 11, 22, 12, 0, tzinfo=UTC)
    ingestor.ingest(
        Feedback(task_id=new_task_id(), rating=FeedbackRating.up, tags=["fast"]),
        recorded_at=now - timedelta(days=1),
    )
    ingestor.ingest(
        Feedback(task_id=new_task_id(), rating=FeedbackRating.down, tags=["citation"]),
        recorded_at=now - timedelta(days=2),
    )
    ingestor.ingest(
        Feedback(task_id=new_task_id(), rating=FeedbackRating.up, tags=["old"]),
        recorded_at=now - timedelta(days=10),
    )

    summary = ingestor.weekly_summary(now=now)
    assert summary.total == 2
    assert summary.up_count == 1
    assert summary.down_count == 1
    assert summary.approval_rate == 0.5
