"""Per-organization OrgPolicy cache with Redis pub/sub invalidation and short TTL.

Callers: API policy router, worker PolicyEvaluator loader.
Constraints: Invalidation propagates <= 5s via pub/sub + TTL fallback; <= 280 LOC.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from packages.contracts.org import OrgPolicy

INVALIDATION_CHANNEL = "org_policy:invalidate"
DEFAULT_TTL_SECONDS = 5.0


class PubSubBus(Protocol):
    """Minimal async pub/sub interface compatible with Redis."""

    async def publish(self, channel: str, message: str) -> int: ...


@dataclass(slots=True)
class _CacheEntry:
    policy: OrgPolicy
    expires_at: float


class PolicyCache:
    """In-process OrgPolicy cache with short TTL and pub/sub invalidation."""

    def __init__(
        self,
        ttl_seconds: float = DEFAULT_TTL_SECONDS,
        bus: PubSubBus | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._ttl = ttl_seconds
        self._bus = bus
        self._clock = clock or time.monotonic
        self._entries: dict[str, _CacheEntry] = {}

    async def get_or_load(
        self,
        org_id: str,
        loader: Callable[[str], Awaitable[OrgPolicy]],
    ) -> OrgPolicy:
        """Return cached OrgPolicy if fresh, otherwise load and cache it."""
        now = self._clock()
        cached = self._entries.get(org_id)
        if cached is not None and now < cached.expires_at:
            return cached.policy
        policy = await loader(org_id)
        self._entries[org_id] = _CacheEntry(policy=policy, expires_at=now + self._ttl)
        return policy

    def set(self, org_id: str, policy: OrgPolicy) -> None:
        """Directly populate cache for org_id."""
        self._entries[org_id] = _CacheEntry(
            policy=policy,
            expires_at=self._clock() + self._ttl,
        )

    async def invalidate(self, org_id: str) -> None:
        """Evict local entry and broadcast invalidation to peer workers."""
        self._entries.pop(org_id, None)
        if self._bus is not None:
            await self._bus.publish(INVALIDATION_CHANNEL, org_id)

    def handle_invalidation_message(self, org_id: str) -> None:
        """Evict local cache when a pub/sub invalidation arrives from another worker."""
        self._entries.pop(org_id, None)


__all__ = ["DEFAULT_TTL_SECONDS", "INVALIDATION_CHANNEL", "PolicyCache", "PubSubBus"]
