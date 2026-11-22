"""Unit tests for `packages.notifications.channels.webhook`."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.contracts.common import UserId, new_ulid
from packages.contracts.notification import Notification, NotificationChannel
from packages.notifications.channels.webhook import WebhookChannel
from packages.platform.webhooks_out.dispatcher import WebhookDispatcher


@pytest.mark.asyncio
@respx.mock
async def test_webhook_channel_dispatches_via_webhooks_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "packages.security.ssrf_guard.default_dns_resolver",
        lambda host, port: ("93.184.216.34",),
    )
    respx.post("https://hooks.example.com/notify").mock(
        return_value=httpx.Response(200)
    )
    dispatcher = WebhookDispatcher()

    async def _lookup(uid: str) -> tuple[str, str]:
        return ("https://hooks.example.com/notify", "whsec")

    ch = WebhookChannel(dispatcher=dispatcher, lookup_target=_lookup)
    try:
        ok = await ch.send(
            Notification(
                user_id=UserId(new_ulid()),
                channel=NotificationChannel.webhook,
                template="task_done",
                payload={"task_id": "t1"},
                dedupe_key="wh-1",
            )
        )
        assert ok is True
    finally:
        await dispatcher.aclose()
