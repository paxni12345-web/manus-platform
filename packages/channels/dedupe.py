"""Event deduplication using event ID and signature hash with TTL.

Callers: Gateway and webhook router.
Constraints: Supports Redis backend or in-memory TTL fallback for unit tests.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from typing import Any

from packages.contracts.channels import ChannelKind


def build_dedupe_key(channel: ChannelKind, event_id: str, signature: str = "") -> str:
    """Build deterministic Redis/cache key for an inbound channel event."""
    sig_hash = hashlib.sha256(signature.encode("utf-8")).hexdigest()[:16]
    return f"channels:dedupe:{channel.value}:{event_id}:{sig_hash}"


@dataclass(slots=True)
class EventDeduplicator:
    """Idempotency guard preventing duplicate processing of retried webhooks."""

    ttl_seconds: int = 300
    redis: Any | None = None
    _memory: dict[str, float] = field(default_factory=dict)

    async def mark_if_new(
        self,
        channel: ChannelKind,
        event_id: str,
        *,
        signature: str = "",
        now_ts: float | None = None,
    ) -> bool:
        """Return True if event is new and marked; False if already seen within TTL."""
        key = build_dedupe_key(channel, event_id, signature)
        if self.redis is not None:
            result = await self.redis.set(key, "1", ex=self.ttl_seconds, nx=True)
            return bool(result)

        now = time.monotonic() if now_ts is None else now_ts
        self._evict_expired(now)
        if key in self._memory:
            return False
        self._memory[key] = now + self.ttl_seconds
        return True

    def _evict_expired(self, now: float) -> None:
        expired = [k for k, exp in self._memory.items() if exp <= now]
        for k in expired:
            del self._memory[k]


__all__ = ["EventDeduplicator", "build_dedupe_key"]
