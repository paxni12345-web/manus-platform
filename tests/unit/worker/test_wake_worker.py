"""Unit tests for apps/worker/wake_worker.py."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from apps.worker.wake_worker import WakeWorker


async def test_wake_worker_polls_and_enqueues_due_tasks() -> None:
    """Enqueues due sleeping tasks and records woken task IDs."""
    enqueued: list[dict[str, Any]] = []

    async def fetch_due(_now: datetime) -> list[dict[str, Any]]:
        return [{"task_id": "t-sleep-1"}, {"task_id": "t-sleep-2"}]

    async def enqueue(item: dict[str, Any]) -> None:
        enqueued.append(item)

    worker = WakeWorker(fetch_due_fn=fetch_due, enqueue_fn=enqueue)
    count = await worker.poll_once()
    assert count == 2
    assert worker.woken_ids == ["t-sleep-1", "t-sleep-2"]
    assert len(enqueued) == 2
