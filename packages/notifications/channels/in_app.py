"""In-app notification channel persisting records for UI SSE/REST polling.

Callers: NotificationService.
Constraints: Stores notification in-memory or via injected async persist callback.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from packages.contracts.notification import Notification

PersistInAppFn = Callable[[Notification], Awaitable[None]]


class InAppChannel:
    """Persists in-app notifications for UI bell/inbox display."""

    def __init__(self, *, persist_fn: PersistInAppFn | None = None) -> None:
        self._persist_fn = persist_fn
        self.delivered: list[Notification] = []

    async def send(self, notification: Notification) -> bool:
        """Persist in-app notification and return True."""
        self.delivered.append(notification)
        if self._persist_fn is not None:
            await self._persist_fn(notification)
        return True


__all__ = ["InAppChannel", "PersistInAppFn"]
