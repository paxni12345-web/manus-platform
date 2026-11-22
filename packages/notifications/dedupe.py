"""Windowed notification deduplication store.

Callers: NotificationService and notification_worker.
Constraints: Drops duplicate (user_id, channel, dedupe_key) within window_s.
"""

from __future__ import annotations

import time


class NotificationDeduper:
    """In-memory / Redis-compatible windowed deduplication guard."""

    def __init__(self, *, window_seconds: float = 300.0) -> None:
        self._window_seconds = window_seconds
        self._seen: dict[tuple[str, str, str], float] = {}

    def check_and_mark(
        self,
        *,
        user_id: str,
        channel: str,
        dedupe_key: str,
        now: float | None = None,
    ) -> bool:
        """Return True if novel (and mark seen); False if duplicate within window."""
        current = now if now is not None else time.monotonic()
        key = (user_id, channel, dedupe_key)
        expires_at = self._seen.get(key)
        if expires_at is not None and expires_at > current:
            return False
        self._seen[key] = current + self._window_seconds
        return True


__all__ = ["NotificationDeduper"]
