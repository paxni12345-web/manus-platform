"""Webhook notification channel delegating to platform.webhooks_out.dispatcher.

Callers: NotificationService.
Constraints: Projects payload safely and dispatches via WebhookDispatcher.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.notification import Notification
from packages.contracts.webhook_out import DeliveryStatus
from packages.platform.webhooks_out.dispatcher import WebhookDispatcher
from packages.platform.webhooks_out.events import project_event

LookupWebhookTargetFn = Callable[[str], Awaitable[tuple[str, str] | None]]


class WebhookChannel:
    """Delivers notifications to user/org configured outbound webhooks."""

    def __init__(
        self,
        *,
        dispatcher: WebhookDispatcher,
        lookup_target: LookupWebhookTargetFn,
    ) -> None:
        self._dispatcher = dispatcher
        self._lookup_target = lookup_target

    async def send(self, notification: Notification) -> bool:
        """Dispatch notification to user's active webhook endpoint if configured."""
        target = await self._lookup_target(notification.user_id)
        if target is None:
            return False
        url, secret = target
        payload = project_event(
            event_id=new_ulid(),
            event_type=f"notification.{notification.template}",
            occurred_at=utc_now().isoformat(),
            data=dict(notification.payload),
        )
        res = await self._dispatcher.dispatch(url=url, secret=secret, payload=payload)
        return res.status == DeliveryStatus.delivered


__all__ = ["LookupWebhookTargetFn", "WebhookChannel"]
