"""Unit tests for `packages.notifications.channels.webpush`."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.contracts.common import UserId, new_ulid
from packages.contracts.notification import Notification, NotificationChannel
from packages.notifications.channels.webpush import PushSubscription, WebPushChannel


@pytest.mark.asyncio
@respx.mock
async def test_webpush_channel_deletes_410_expired_subscriptions() -> None:
    deleted: list[str] = []

    async def _lookup(uid: str) -> list[PushSubscription]:
        return [
            PushSubscription("sub-1", "https://push.example.com/1", "k1", "a1"),
            PushSubscription("sub-2", "https://push.example.com/2", "k2", "a2"),
        ]

    async def _delete(sub_id: str) -> None:
        deleted.append(sub_id)

    respx.post("https://push.example.com/1").mock(return_value=httpx.Response(410))
    respx.post("https://push.example.com/2").mock(return_value=httpx.Response(201))

    ch = WebPushChannel(lookup_subscriptions=_lookup, delete_subscription=_delete)
    try:
        ok = await ch.send(
            Notification(
                user_id=UserId(new_ulid()),
                channel=NotificationChannel.webpush,
                template="task_done",
                payload={"task_title": "Done"},
                dedupe_key="wp-1",
            )
        )
        assert ok is True
        assert deleted == ["sub-1"]
    finally:
        await ch.aclose()
