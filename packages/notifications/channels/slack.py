"""Slack connector notification channel.

Callers: NotificationService.
Constraints: Gracefully skips (returns False) if user has no linked Slack account.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from packages.contracts.notification import Notification
from packages.notifications.templates.renderer import TemplateRenderer

LookupSlackTargetFn = Callable[[str], Awaitable[tuple[str, str] | None]]
PostSlackFn = Callable[[str, str, str], Awaitable[None]]


class SlackChannel:
    """Delivers notifications via the user's linked Slack connector."""

    def __init__(
        self,
        *,
        lookup_target: LookupSlackTargetFn,
        post_message: PostSlackFn,
        renderer: TemplateRenderer | None = None,
    ) -> None:
        self._lookup_target = lookup_target
        self._post_message = post_message
        self._renderer = renderer or TemplateRenderer()

    async def send(self, notification: Notification) -> bool:
        """Post notification to Slack channel if linked; otherwise skip cleanly."""
        target = await self._lookup_target(notification.user_id)
        if target is None:
            return False
        account_id, channel_id = target
        locale = str(notification.payload.get("locale", "th"))
        text = self._renderer.render(
            notification.template, context=dict(notification.payload), locale=locale
        )
        await self._post_message(account_id, channel_id, text)
        return True


__all__ = ["LookupSlackTargetFn", "PostSlackFn", "SlackChannel"]
