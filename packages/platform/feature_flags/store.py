"""Feature flag store combining DB/in-memory state with environment overrides.

Callers: FeatureFlagService and admin flag endpoints.
Constraints: Environment variable `FF_<KEY>` always overrides stored flag state.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class FlagRecord:
    """Stored feature flag state and targeting rules."""

    key: str
    enabled: bool
    rules: dict[str, Any] = field(default_factory=dict)


class FeatureFlagStore:
    """In-memory/DB-backed flag store where env overrides win."""

    def __init__(
        self,
        *,
        initial: dict[str, FlagRecord] | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        self._records: dict[str, FlagRecord] = dict(initial or {})
        self._environ = environ if environ is not None else os.environ

    def _env_override(self, key: str) -> bool | None:
        env_key = f"FF_{key.upper()}"
        raw = self._environ.get(env_key)
        if raw is None:
            return None
        return raw.strip().lower() in {"1", "true", "yes", "on"}

    async def get(self, key: str) -> FlagRecord:
        """Fetch flag record with env override taking precedence."""
        rec = self._records.get(key) or FlagRecord(key=key, enabled=False, rules={})
        override = self._env_override(key)
        if override is not None:
            return FlagRecord(key=key, enabled=override, rules=rec.rules)
        return rec

    async def set(
        self, key: str, *, enabled: bool, rules: dict[str, Any] | None = None
    ) -> FlagRecord:
        """Persist flag state in the backing store."""
        rec = FlagRecord(key=key, enabled=enabled, rules=dict(rules or {}))
        self._records[key] = rec
        return rec

    async def list_all(self) -> list[FlagRecord]:
        """List all known flags with env overrides applied."""
        keys = sorted(self._records.keys())
        return [await self.get(k) for k in keys]


__all__ = ["FeatureFlagStore", "FlagRecord"]
