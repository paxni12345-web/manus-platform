"""Unit tests for ScheduleNotificationBridge deduplication."""

from __future__ import annotations

from packages.contracts.common import new_user_id
from packages.contracts.notification import Notification
from packages.contracts.schedule import JobRunStatus
from packages.scheduler.notifications import ScheduleNotificationBridge


class _FakeSink:
    def __init__(self) -> None:
        self.sent: list[Notification] = []

    async def send(self, notification: Notification) -> None:
        self.sent.append(notification)


async def test_schedule_notification_bridge_dedupes() -> None:
    sink = _FakeSink()
    bridge = ScheduleNotificationBridge(sink=sink)
    uid = new_user_id()

    n1 = await bridge.notify_run_outcome(
        user_id=uid,
        schedule_id="s1",
        job_run_id="r1",
        status=JobRunStatus.done,
    )
    n2 = await bridge.notify_run_outcome(
        user_id=uid,
        schedule_id="s1",
        job_run_id="r1",
        status=JobRunStatus.done,
    )
    assert n1 is not None
    assert n2 is None
    assert len(sink.sent) == 1
