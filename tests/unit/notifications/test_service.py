"""Unit tests for `packages.notifications.service`."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId, new_ulid
from packages.contracts.notification import Notification, NotificationChannel
from packages.notifications.channels.in_app import InAppChannel
from packages.notifications.service import NotificationService


@pytest.mark.asyncio
async def test_notification_service_respects_prefs_and_dedupe() -> None:
    in_app = InAppChannel()
    svc = NotificationService(channels={NotificationChannel.in_app: in_app})
    uid = UserId(new_ulid())
    notif = Notification(
        user_id=uid,
        channel=NotificationChannel.in_app,
        template="task_done",
        payload={"task_title": "Demo"},
        dedupe_key="task_done:t1",
    )

    # Disabled by user preference -> skipped
    assert (
        await svc.dispatch(notif, user_matrix={"task_done": {"in_app": False}}) is False
    )
    assert in_app.delivered == []

    # Enabled -> sent once, deduplicated second time
    assert await svc.dispatch(notif) is True
    assert await svc.dispatch(notif) is False
    assert len(in_app.delivered) == 1
