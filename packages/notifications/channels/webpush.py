"""Web Push (VAPID) notification channel handling 410 Gone subscription expiry.

Callers: NotificationService.
Constraints: Deletes expired push subscriptions when push endpoint returns 410.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from packages.contracts.notification import Notification
from packages.notifications.channels.base import ChannelDeliveryError


@dataclass(frozen=True, slots=True)
class PushSubscription:
    """Stored browser Web Push subscription endpoint and keys."""

    id: str
    endpoint: str
    p256dh: str
    auth: str


LookupSubscriptionsFn = Callable[[str], Awaitable[list[PushSubscription]]]
DeleteSubscriptionFn = Callable[[str], Awaitable[None]]


class WebPushChannel:
    """Delivers Web Push notifications and prunes 410 Gone subscriptions."""

    def __init__(
        self,
        *,
        lookup_subscriptions: LookupSubscriptionsFn,
        delete_subscription: DeleteSubscriptionFn,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._lookup = lookup_subscriptions
        self._delete = delete_subscription
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient(timeout=10.0)

    async def send(self, notification: Notification) -> bool:
        """Send Web Push to all active subscriptions for user_id."""
        subs = await self._lookup(notification.user_id)
        if not subs:
            return False
        sent_any = False
        body = {
            "template": notification.template,
            "payload": dict(notification.payload),
        }
        for sub in subs:
            try:
                resp = await self._client.post(sub.endpoint, json=body)
            except httpx.HTTPError as exc:
                raise ChannelDeliveryError("webpush", str(exc)) from exc
            if resp.status_code in (404, 410):
                await self._delete(sub.id)
                continue
            if 200 <= resp.status_code < 300:
                sent_any = True
            else:
                raise ChannelDeliveryError(
                    "webpush", f"Push endpoint returned {resp.status_code}"
                )
        return sent_any

    async def aclose(self) -> None:
        """Close the owned AsyncClient."""
        if self._owns_client:
            await self._client.aclose()


__all__ = [
    "DeleteSubscriptionFn",
    "LookupSubscriptionsFn",
    "PushSubscription",
    "WebPushChannel",
]
