"""NotificationService routing notifications across user/org preferences.

Callers: API notifications router and notification_worker.
Constraints: Enforces preference matrix, dedupe window, rate cap, and retries.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping

from packages.contracts.notification import Notification, NotificationChannel
from packages.notifications.channels.base import (
    ChannelDeliveryError,
    NotificationChannelPort,
)
from packages.notifications.dedupe import NotificationDeduper
from packages.notifications.preferences import is_channel_enabled
from packages.notifications.rate_limit import NotificationRateLimiter


class NotificationService:
    """Routes notifications to configured channels with dedupe and rate limits."""

    def __init__(
        self,
        *,
        channels: Mapping[NotificationChannel, NotificationChannelPort],
        deduper: NotificationDeduper | None = None,
        rate_limiter: NotificationRateLimiter | None = None,
        max_retries: int = 2,
    ) -> None:
        self._channels = dict(channels)
        self._deduper = deduper or NotificationDeduper()
        self._rate_limiter = rate_limiter or NotificationRateLimiter()
        self._max_retries = max(0, max_retries)

    async def dispatch(
        self,
        notification: Notification,
        *,
        user_matrix: dict[str, dict[str, bool]] | None = None,
        org_overrides: dict[str, dict[str, bool]] | None = None,
    ) -> bool:
        """Send notification if enabled by prefs, not deduplicated, and within cap."""
        channel_name = notification.channel.value
        if not is_channel_enabled(
            event_type=notification.template,
            channel=channel_name,
            user_matrix=user_matrix,
            org_overrides=org_overrides,
        ):
            return False

        if not self._deduper.check_and_mark(
            user_id=notification.user_id,
            channel=channel_name,
            dedupe_key=notification.dedupe_key,
        ):
            return False

        if not self._rate_limiter.allow(
            user_id=notification.user_id, channel=channel_name
        ):
            return False

        adapter = self._channels.get(notification.channel)
        if adapter is None:
            return False

        for attempt in range(self._max_retries + 1):
            try:
                return await adapter.send(notification)
            except ChannelDeliveryError as exc:
                if not exc.retryable or attempt >= self._max_retries:
                    raise
                await asyncio.sleep(0.01 * (attempt + 1))
        return False


__all__ = ["NotificationService"]
