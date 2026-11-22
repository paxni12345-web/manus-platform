"""Unit tests for BatchScheduler."""

from __future__ import annotations

from packages.contracts.llm import LLMMessage, LLMRequest, LLMRole, TextBlock
from packages.llm.batch.batch_scheduler import (
    BatchCandidate,
    BatchScheduler,
    BatchTaskPriority,
)


def _req(text: str) -> LLMRequest:
    return LLMRequest(
        model="gpt-4o-mini",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text=text)])],
    )


def test_urgent_and_tight_deadline_tasks_never_enter_batch() -> None:
    scheduler = BatchScheduler(max_batch_size=2, min_deadline_seconds_for_batch=300.0)

    urgent = scheduler.enqueue(
        BatchCandidate("u1", _req("now"), priority=BatchTaskPriority.urgent)
    )
    assert urgent.queued_for_batch is False
    assert urgent.reason == "urgent_priority_bypass"

    tight = scheduler.enqueue(BatchCandidate("t1", _req("soon"), deadline_seconds=30.0))
    assert tight.queued_for_batch is False
    assert tight.reason == "deadline_too_tight"
    assert scheduler.pending_count == 0


def test_background_tasks_batch_and_flush() -> None:
    scheduler = BatchScheduler(max_batch_size=2)
    d1 = scheduler.enqueue(
        BatchCandidate("b1", _req("eval1"), priority=BatchTaskPriority.background)
    )
    assert d1.queued_for_batch is True
    assert scheduler.pop_ready_batch() == []

    d2 = scheduler.enqueue(
        BatchCandidate("b2", _req("eval2"), priority=BatchTaskPriority.normal)
    )
    assert d2.queued_for_batch is True
    ready = scheduler.pop_ready_batch()
    assert [item.custom_id for item in ready] == ["b1", "b2"]
    assert scheduler.pending_count == 0
