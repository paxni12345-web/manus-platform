"""Per-account and per-provider token bucket rate limiter.

Callers: Connector clients and ConnectorService.
Constraints: Supports Retry-After backoff; safe under concurrent asyncio tasks.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass

from packages.connectors.errors import RateLimitedError


@dataclass
class _Bucket:
    tokens: float
    last_refill: float
    blocked_until: float = 0.0


class ConnectorRateLimiter:
    """In-process async token bucket rate limiter keyed by (provider, account_id)."""

    def __init__(
        self,
        *,
        capacity: float = 10.0,
        refill_per_second: float = 5.0,
    ) -> None:
        self._capacity = capacity
        self._refill_per_second = refill_per_second
        self._buckets: dict[tuple[str, str], _Bucket] = {}
        self._lock = asyncio.Lock()

    async def acquire(self, provider: str, account_id: str) -> None:
        """Consume one token or raise RateLimitedError if exhausted or backed off."""
        key = (provider, account_id)
        async with self._lock:
            now = time.monotonic()
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=self._capacity, last_refill=now)
                self._buckets[key] = bucket

            if bucket.blocked_until > now:
                raise RateLimitedError(
                    provider, retry_after_s=round(bucket.blocked_until - now, 3)
                )

            elapsed = max(0.0, now - bucket.last_refill)
            bucket.tokens = min(
                self._capacity, bucket.tokens + elapsed * self._refill_per_second
            )
            bucket.last_refill = now
            if bucket.tokens < 1.0:
                wait_s = (1.0 - bucket.tokens) / max(self._refill_per_second, 0.001)
                raise RateLimitedError(provider, retry_after_s=round(wait_s, 3))
            bucket.tokens -= 1.0

    async def set_retry_after(
        self, provider: str, account_id: str, retry_after_s: float
    ) -> None:
        """Record an upstream Retry-After cooldown window."""
        key = (provider, account_id)
        async with self._lock:
            now = time.monotonic()
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=0.0, last_refill=now)
                self._buckets[key] = bucket
            bucket.blocked_until = max(
                bucket.blocked_until, now + max(0.0, retry_after_s)
            )


__all__ = ["ConnectorRateLimiter"]
