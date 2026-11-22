"""Unit tests for `apps.worker.notification_worker`."""

from __future__ import annotations

import pytest

from apps.worker.notification_worker import NotificationWorker
from packages.contracts.common import UserId, new_ulid
from packages.contracts.notification import Notification, NotificationChannel
from packages.notifications.channels.in_app import InAppChannel
from packages.notifications.service import NotificationService


@pytest.mark.asyncio
async def test_notification_worker_deduplicates_batch() -> None:
    in_app = InAppChannel()
    svc = NotificationService(channels={NotificationChannel.in_app: in_app})
    worker = NotificationWorker(svc)
    uid = UserId(new_ulid())
    n1 = Notification(
        user_id=uid,
        channel=NotificationChannel.in_app,
        template="task_done",
        payload={"task_title": "A"},
        dedupe_key="same-key",
    )
    summary = await worker.process_batch([n1, n1])
    assert summary == {"sent": 1, "skipped": 1}
