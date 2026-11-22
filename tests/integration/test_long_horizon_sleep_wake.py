"""Integration test: long-horizon sleep_task -> due_tasks & wake_by_event."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.agent_core.long_horizon.wake_scheduler import WakeScheduler


@pytest.mark.integration
def test_long_horizon_sleep_and_wake_by_time_and_event() -> None:
    sched = WakeScheduler()
    now = datetime(2026, 11, 22, 10, 0, tzinfo=UTC)

    sched.sleep_task(
        "t-time",
        wake_at=now + timedelta(minutes=10),
        reason="Wait for batch window",
    )
    sched.sleep_task(
        "t-event",
        wake_at=now + timedelta(hours=2),
        reason="Wait for webhook",
        wake_event="invoice.paid",
    )

    assert sched.due_tasks(now=now + timedelta(minutes=5)) == []
    due = sched.due_tasks(now=now + timedelta(minutes=11))
    assert [r.task_id for r in due] == ["t-time"]

    woken = sched.wake_by_event("invoice.paid")
    assert [r.task_id for r in woken] == ["t-event"]
