"""Flood protection rate limiter per trigger and owner.

Callers: TriggerIngestWorker, webhook trigger handler, and unit tests.
Constraints: Raises AppError(RATE_LIMITED) when max_events per window exceeded.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque

from packages.contracts.errors import AppError, ErrorCode


class TriggerRateLimiter:
    """Sliding-window rate limiter keyed by (owner_id, trigger_id)."""

    def __init__(self, *, max_events: int = 30, window_seconds: float = 60.0) -> None:
        self._max_events = max(1, max_events)
        self._window = max(0.1, window_seconds)
        self._buckets: dict[tuple[str, str], deque[float]] = defaultdict(deque)

    def check_and_record(
        self, *, owner_id: str, trigger_id: str, now: float | None = None
    ) -> None:
        """Record an event or raise AppError(RATE_LIMITED) if flood detected."""
        ts = time.monotonic() if now is None else now
        key = (owner_id, trigger_id)
        bucket = self._buckets[key]
        cutoff = ts - self._window
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self._max_events:
            raise AppError(
                ErrorCode.RATE_LIMITED,
                f"Trigger {trigger_id!r} rate limit exceeded",
            )
        bucket.append(ts)


__all__ = ["TriggerRateLimiter"]
