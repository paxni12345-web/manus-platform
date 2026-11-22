"""Thread-safe per-provider API key pool with rate-limit cooldown and banning.

Callers: Provider adapters, BYOK resolver, and unit tests.
Constraints: Never logs raw API keys (uses key_id only in logs/repr).
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from pydantic import SecretStr

from packages.llm.base import unwrap_secret
from packages.observability.logging import get_logger

_LOG = get_logger("manus.llm.keys.key_pool")


class KeyStatus(StrEnum):
    """Availability status of a pooled API key."""

    active = "active"
    cooling_down = "cooling_down"
    banned = "banned"


@dataclass(frozen=True, slots=True)
class KeySlot:
    """Public handle for an acquired API key (secret wrapped in SecretStr)."""

    provider: str
    key_id: str
    secret: SecretStr

    def get_plaintext(self) -> str:
        """Return unwrapped plaintext key for authorization header construction."""
        return unwrap_secret(self.secret) or ""


@dataclass(slots=True)
class _PooledKey:
    provider: str
    key_id: str
    secret: SecretStr
    status: KeyStatus = KeyStatus.active
    cooldown_until: float = 0.0
    ban_reason: str | None = None


class KeyPool:
    """Rotates healthy API keys per provider and rests rate-limited/banned keys."""

    def __init__(self, *, clock_fn: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock_fn
        self._lock = threading.Lock()
        self._keys: dict[str, list[_PooledKey]] = {}
        self._cursors: dict[str, int] = {}

    def register(self, provider: str, key_id: str, api_key: str | SecretStr) -> None:
        """Register an API key under provider and opaque key_id."""
        cleaned = unwrap_secret(api_key)
        if not cleaned:
            raise ValueError("API key must not be empty")
        secret = api_key if isinstance(api_key, SecretStr) else SecretStr(cleaned)
        with self._lock:
            pool = self._keys.setdefault(provider, [])
            if any(k.key_id == key_id for k in pool):
                raise ValueError(
                    f"Duplicate key_id {key_id!r} for provider {provider!r}"
                )
            pool.append(_PooledKey(provider=provider, key_id=key_id, secret=secret))
            self._cursors.setdefault(provider, 0)

    def acquire(self, provider: str) -> KeySlot | None:
        """Return next active KeySlot for provider via round-robin, or None."""
        with self._lock:
            pool = self._keys.get(provider, [])
            if not pool:
                return None
            now = self._clock()
            n = len(pool)
            start = self._cursors.get(provider, 0) % n
            for offset in range(n):
                idx = (start + offset) % n
                entry = pool[idx]
                if entry.status == KeyStatus.banned:
                    continue
                if entry.status == KeyStatus.cooling_down:
                    if now < entry.cooldown_until:
                        continue
                    entry.status = KeyStatus.active
                    entry.cooldown_until = 0.0
                self._cursors[provider] = (idx + 1) % n
                return KeySlot(
                    provider=entry.provider,
                    key_id=entry.key_id,
                    secret=entry.secret,
                )
            return None

    def mark_rate_limited(
        self, provider: str, key_id: str, *, cooldown_seconds: float = 30.0
    ) -> None:
        """Rest key_id for cooldown_seconds after hitting a provider rate limit."""
        with self._lock:
            for entry in self._keys.get(provider, []):
                if entry.key_id == key_id and entry.status != KeyStatus.banned:
                    entry.status = KeyStatus.cooling_down
                    entry.cooldown_until = self._clock() + max(0.0, cooldown_seconds)
                    _LOG.info(
                        "api_key_cooling_down",
                        provider=provider,
                        key_id=key_id,
                        cooldown_seconds=cooldown_seconds,
                    )
                    return

    def ban_key(
        self, provider: str, key_id: str, *, reason: str = "auth_error"
    ) -> None:
        """Permanently ban key_id from rotation until explicitly restored."""
        with self._lock:
            for entry in self._keys.get(provider, []):
                if entry.key_id == key_id:
                    entry.status = KeyStatus.banned
                    entry.ban_reason = reason
                    _LOG.warning(
                        "api_key_banned",
                        provider=provider,
                        key_id=key_id,
                        reason=reason,
                    )
                    return

    def status_of(self, provider: str, key_id: str) -> KeyStatus | None:
        """Return current KeyStatus for key_id, refreshing expired cooldowns."""
        with self._lock:
            now = self._clock()
            for entry in self._keys.get(provider, []):
                if entry.key_id == key_id:
                    if (
                        entry.status == KeyStatus.cooling_down
                        and now >= entry.cooldown_until
                    ):
                        entry.status = KeyStatus.active
                        entry.cooldown_until = 0.0
                    return entry.status
            return None


__all__ = ["KeyPool", "KeySlot", "KeyStatus"]
