"""Unit tests for `packages.notifications.channels.line`."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId, new_ulid
from packages.contracts.notification import Notification, NotificationChannel
from packages.notifications.channels.line import LineChannel


@pytest.mark.asyncio
async def test_line_channel_skips_when_unlinked_and_pushes_when_linked() -> None:
    pushed: list[tuple[str, str, str]] = []

    async def _push(acc: str, uid: str, text: str) -> None:
        pushed.append((acc, uid, text))

    async def _none(uid: str) -> None:
        return None

    unlinked = LineChannel(lookup_target=_none, push_message=_push)
    notif = Notification(
        user_id=UserId(new_ulid()),
        channel=NotificationChannel.line,
        template="task_done",
        payload={"task_title": "Sync"},
        dedupe_key="ln-1",
    )
    assert await unlinked.send(notif) is False

    async def _found(uid: str) -> tuple[str, str]:
        return ("acc-1", "U999")

    linked = LineChannel(lookup_target=_found, push_message=_push)
    assert await linked.send(notif) is True
    assert len(pushed) == 1
