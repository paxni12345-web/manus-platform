"""Redis-backed TTL idempotency store for worker message deduplication.

Callers: apps.worker.runner, queue consumers, worker unit tests.
Constraints: Atomic SET NX EX acquisition; rejects empty idempotency keys.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

DEFAULT_IDEMPOTENCY_PREFIX = "manus:idemp:"
DEFAULT_IDEMPOTENCY_TTL_SECONDS = 86_400


@runtime_checkable
class AsyncIdempotencyRedis(Protocol):
    """Minimal async Redis protocol required for idempotency operations."""

    async def set(
        self,
        name: str,
        value: str,
        *,
        ex: int | None = None,
        nx: bool = False,
    ) -> Any: ...

    async def get(self, name: str) -> Any: ...

    async def exists(self, *names: str) -> int: ...

    async def delete(self, *names: str) -> int: ...


def _decode_opt(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return str(value)


class IdempotencyStore:
    """Tracks processed idempotency keys in Redis with bounded TTL."""

    def __init__(
        self,
        redis_client: AsyncIdempotencyRedis,
        *,
        prefix: str = DEFAULT_IDEMPOTENCY_PREFIX,
        default_ttl_seconds: int = DEFAULT_IDEMPOTENCY_TTL_SECONDS,
    ) -> None:
        if default_ttl_seconds <= 0:
            raise ValueError("default_ttl_seconds must be positive")
        self._redis = redis_client
        self._prefix = prefix
        self._default_ttl_seconds = default_ttl_seconds

    def make_key(self, idempotency_key: str) -> str:
        """Validate and namespace an idempotency key for Redis storage."""
        cleaned = idempotency_key.strip()
        if not cleaned:
            raise ValueError("idempotency_key must not be empty")
        return f"{self._prefix}{cleaned}"

    async def acquire(
        self,
        idempotency_key: str,
        *,
        ttl_seconds: int | None = None,
        state: str = "processing",
    ) -> bool:
        """Atomically claim idempotency_key; returns False if already claimed."""
        ttl = ttl_seconds if ttl_seconds is not None else self._default_ttl_seconds
        if ttl <= 0:
            raise ValueError("ttl_seconds must be positive")
        acquired = await self._redis.set(
            self.make_key(idempotency_key),
            state,
            ex=ttl,
            nx=True,
        )
        return bool(acquired)

    async def is_duplicate(self, idempotency_key: str) -> bool:
        """Return True if idempotency_key has already been claimed or completed."""
        count = await self._redis.exists(self.make_key(idempotency_key))
        return int(count) > 0

    async def get_state(self, idempotency_key: str) -> str | None:
        """Read current marker value stored for idempotency_key, if present."""
        raw = await self._redis.get(self.make_key(idempotency_key))
        return _decode_opt(raw)

    async def mark_completed(
        self,
        idempotency_key: str,
        *,
        ttl_seconds: int | None = None,
        result_ref: str | None = None,
    ) -> None:
        """Record successful completion under idempotency_key with TTL."""
        ttl = ttl_seconds if ttl_seconds is not None else self._default_ttl_seconds
        if ttl <= 0:
            raise ValueError("ttl_seconds must be positive")
        value = f"completed:{result_ref}" if result_ref else "completed"
        await self._redis.set(self.make_key(idempotency_key), value, ex=ttl)

    async def release(self, idempotency_key: str) -> bool:
        """Delete an idempotency marker (for explicit retry before side effects)."""
        deleted = await self._redis.delete(self.make_key(idempotency_key))
        return int(deleted) > 0


__all__ = [
    "AsyncIdempotencyRedis",
    "DEFAULT_IDEMPOTENCY_PREFIX",
    "DEFAULT_IDEMPOTENCY_TTL_SECONDS",
    "IdempotencyStore",
]
