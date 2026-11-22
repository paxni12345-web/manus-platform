"""Unit tests for `packages.notifications.channels.slack`."""

from __future__ import annotations

import pytest

from packages.contracts.common import UserId, new_ulid
from packages.contracts.notification import Notification, NotificationChannel
from packages.notifications.channels.slack import SlackChannel


@pytest.mark.asyncio
async def test_slack_channel_skips_when_unlinked_and_posts_when_linked() -> None:
    posted: list[tuple[str, str, str]] = []

    async def _post(acc: str, chan: str, text: str) -> None:
        posted.append((acc, chan, text))

    async def _none(uid: str) -> None:
        return None

    unlinked = SlackChannel(lookup_target=_none, post_message=_post)
    notif = Notification(
        user_id=UserId(new_ulid()),
        channel=NotificationChannel.slack,
        template="task_done",
        payload={"task_title": "Sync"},
        dedupe_key="sl-1",
    )
    assert await unlinked.send(notif) is False

    async def _found(uid: str) -> tuple[str, str]:
        return ("acc-1", "C123")

    linked = SlackChannel(lookup_target=_found, post_message=_post)
    assert await linked.send(notif) is True
    assert len(posted) == 1
