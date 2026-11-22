"""Unit tests for packages/agent_core/long_horizon/wake_scheduler.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.agent_core.long_horizon.wake_scheduler import WakeScheduler


def test_wake_scheduler_releases_worker_and_wakes_on_time() -> None:
    sched = WakeScheduler()
    now = datetime(2026, 11, 22, 10, 0, tzinfo=UTC)
    rec = sched.sleep_task(
        "task-1", wake_at=now + timedelta(hours=2), reason="wait for report"
    )
    assert rec.sandbox_released is True
    assert rec.worker_released is True
    assert sched.due_tasks(now=now + timedelta(hours=1)) == []

    due = sched.due_tasks(now=now + timedelta(hours=2))
    assert len(due) == 1
    assert due[0].task_id == "task-1"
