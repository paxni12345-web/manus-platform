"""Schedule completion/failure notification bridge with deduplication.

Callers: SchedulerRunner, FailurePolicy handlers, and unit tests.
Constraints: Produces deduplicated Notification contracts per (schedule, run, event).
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from packages.contracts.common import UserId
from packages.contracts.notification import Notification, NotificationChannel
from packages.contracts.schedule import JobRunStatus


@runtime_checkable
class NotificationSink(Protocol):
    """Port for enqueueing outbound notifications."""

    async def send(self, notification: Notification) -> None: ...


class ScheduleNotificationBridge:
    """Builds and dispatches deduplicated notifications for scheduled runs."""

    def __init__(self, sink: NotificationSink | None = None) -> None:
        self._sink = sink
        self._sent_keys: set[str] = set()

    async def notify_run_outcome(
        self,
        *,
        user_id: UserId,
        schedule_id: str,
        job_run_id: str,
        status: JobRunStatus,
        channel: NotificationChannel = NotificationChannel.in_app,
        auto_paused: bool = False,
    ) -> Notification | None:
        """Emit a deduplicated notification for a completed, failed, or paused run."""
        template = (
            "schedule_auto_paused" if auto_paused else f"schedule_run_{status.value}"
        )
        dedupe_key = f"{template}:{schedule_id}:{job_run_id}"
        if dedupe_key in self._sent_keys:
            return None
        self._sent_keys.add(dedupe_key)
        notif = Notification(
            user_id=user_id,
            channel=channel,
            template=template,
            payload={
                "schedule_id": schedule_id,
                "job_run_id": job_run_id,
                "status": status.value,
                "auto_paused": auto_paused,
            },
            dedupe_key=dedupe_key,
        )
        if self._sink is not None:
            await self._sink.send(notif)
        return notif


__all__ = ["NotificationSink", "ScheduleNotificationBridge"]
