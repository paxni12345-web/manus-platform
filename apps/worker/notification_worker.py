"""Background worker consuming queued notifications via NotificationService.

Callers: apps.worker.main and notification_worker unit tests.
Constraints: Enforces deduplication and preference checks per delivery.
"""

from __future__ import annotations

from collections.abc import Iterable

from packages.contracts.notification import Notification
from packages.notifications.service import NotificationService


class NotificationWorker:
    """Processes batches of queued Notification messages."""

    def __init__(self, service: NotificationService) -> None:
        self._service = service

    async def process_batch(
        self,
        notifications: Iterable[Notification],
        *,
        user_matrices: dict[str, dict[str, dict[str, bool]]] | None = None,
        org_overrides: dict[str, dict[str, bool]] | None = None,
    ) -> dict[str, int]:
        """Dispatch each notification and return sent vs skipped counts."""
        sent = 0
        skipped = 0
        matrices = user_matrices or {}
        for notif in notifications:
            ok = await self._service.dispatch(
                notif,
                user_matrix=matrices.get(notif.user_id),
                org_overrides=org_overrides,
            )
            if ok:
                sent += 1
            else:
                skipped += 1
        return {"sent": sent, "skipped": skipped}


__all__ = ["NotificationWorker"]
