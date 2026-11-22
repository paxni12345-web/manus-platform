"""Unit tests for `packages.notifications.channels.email`."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId, new_ulid
from packages.contracts.notification import Notification, NotificationChannel
from packages.notifications.channels.email import EmailChannel, EmailMessage


@pytest.mark.asyncio
async def test_email_channel_includes_list_unsubscribe_header() -> None:
    sent: list[EmailMessage] = []

    async def _send(msg: EmailMessage) -> None:
        sent.append(msg)

    async def _lookup(uid: str) -> str | None:
        return "user@example.com"

    ch = EmailChannel(sender_fn=_send, lookup_email=_lookup)
    ok = await ch.send(
        Notification(
            user_id=UserId(new_ulid()),
            channel=NotificationChannel.email,
            template="task_done",
            payload={"task_title": "Report", "locale": "en"},
            dedupe_key="d1",
        )
    )
    assert ok is True
    assert len(sent) == 1
    assert "List-Unsubscribe" in sent[0].headers
    assert "Report" in sent[0].html_body
