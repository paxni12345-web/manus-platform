"""Cached feature flag evaluation service with explicit invalidation.

Callers: API status/flags router, toolset filters, and worker loops.
Constraints: Disabled flags return False; cache invalidated on update.
"""

from __future__ import annotations

import time
from typing import Any

from packages.platform.feature_flags.rules import FlagContext, evaluate_flag_rules
from packages.platform.feature_flags.store import FeatureFlagStore, FlagRecord


class FeatureFlagService:
    """TTL-cached feature flag evaluator backed by FeatureFlagStore."""

    def __init__(
        self,
        store: FeatureFlagStore,
        *,
        ttl_seconds: float = 30.0,
    ) -> None:
        self._store = store
        self._ttl_seconds = ttl_seconds
        self._cache: dict[str, tuple[FlagRecord, float]] = {}

    async def _get_cached(self, key: str) -> FlagRecord:
        now = time.monotonic()
        entry = self._cache.get(key)
        if entry is not None and entry[1] > now:
            return entry[0]
        rec = await self._store.get(key)
        self._cache[key] = (rec, now + self._ttl_seconds)
        return rec

    async def is_enabled(self, key: str, *, context: FlagContext | None = None) -> bool:
        """Evaluate whether flag `key` is enabled for the given context."""
        rec = await self._get_cached(key)
        return evaluate_flag_rules(
            key,
            enabled=rec.enabled,
            rules=rec.rules,
            context=context or FlagContext(),
        )

    async def set_flag(
        self, key: str, *, enabled: bool, rules: dict[str, Any] | None = None
    ) -> FlagRecord:
        """Update flag in store and invalidate cache."""
        rec = await self._store.set(key, enabled=enabled, rules=rules)
        self._cache.pop(key, None)
        return rec

    def invalidate(self, key: str | None = None) -> None:
        """Clear a single cached flag or the entire cache."""
        if key is None:
            self._cache.clear()
        else:
            self._cache.pop(key, None)


__all__ = ["FeatureFlagService"]
