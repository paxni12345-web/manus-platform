"""LINE Messaging connector notification channel.

Callers: NotificationService.
Constraints: Gracefully skips (returns False) if user has no linked LINE account.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from packages.contracts.notification import Notification
from packages.notifications.templates.renderer import TemplateRenderer

LookupLineTargetFn = Callable[[str], Awaitable[tuple[str, str] | None]]
PushLineFn = Callable[[str, str, str], Awaitable[None]]


class LineChannel:
    """Delivers notifications via the user's linked LINE Messaging connector."""

    def __init__(
        self,
        *,
        lookup_target: LookupLineTargetFn,
        push_message: PushLineFn,
        renderer: TemplateRenderer | None = None,
    ) -> None:
        self._lookup_target = lookup_target
        self._push_message = push_message
        self._renderer = renderer or TemplateRenderer()

    async def send(self, notification: Notification) -> bool:
        """Push notification to LINE if linked; otherwise skip cleanly."""
        target = await self._lookup_target(notification.user_id)
        if target is None:
            return False
        account_id, line_user_id = target
        locale = str(notification.payload.get("locale", "th"))
        text = self._renderer.render(
            notification.template, context=dict(notification.payload), locale=locale
        )
        await self._push_message(account_id, line_user_id, text)
        return True


__all__ = ["LineChannel", "LookupLineTargetFn", "PushLineFn"]
