"""Protocol interface for notification delivery channels.

Callers: NotificationService and concrete channel implementations.
Constraints: Every channel implements async send(notification) -> bool.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from packages.contracts.notification import Notification


class ChannelDeliveryError(RuntimeError):
    """Raised when a channel fails to deliver a notification."""

    def __init__(self, channel: str, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.channel = channel
        self.retryable = retryable


@runtime_checkable
class NotificationChannelPort(Protocol):
    """Port implemented by all notification delivery channels."""

    async def send(self, notification: Notification) -> bool:
        """Deliver notification; return True if sent, False if skipped."""
        ...


__all__ = ["ChannelDeliveryError", "NotificationChannelPort"]
