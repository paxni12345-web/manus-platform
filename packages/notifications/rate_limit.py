"""Per-user and per-channel notification rate cap.

Callers: NotificationService.
Constraints: Caps burst floods per (user_id, channel) within window_seconds.
"""

from __future__ import annotations

import time
from collections import deque


class NotificationRateLimiter:
    """Sliding-window rate limiter per (user_id, channel)."""

    def __init__(
        self, *, max_per_window: int = 10, window_seconds: float = 60.0
    ) -> None:
        self._max_per_window = max(1, max_per_window)
        self._window_seconds = window_seconds
        self._windows: dict[tuple[str, str], deque[float]] = {}

    def allow(self, *, user_id: str, channel: str, now: float | None = None) -> bool:
        """Return True if under the rate cap and record the send timestamp."""
        current = now if now is not None else time.monotonic()
        cutoff = current - self._window_seconds
        q = self._windows.setdefault((user_id, channel), deque())
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= self._max_per_window:
            return False
        q.append(current)
        return True


__all__ = ["NotificationRateLimiter"]
