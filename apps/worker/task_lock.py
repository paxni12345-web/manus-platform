"""Distributed Redis task lease lock with monotonic fencing tokens.

Callers: apps.worker.runner, task execution lifecycle, worker unit tests.
Constraints: Owner-checked Lua renew/release scripts; auto-renews lease in hold().
"""

from __future__ import annotations

import asyncio
import contextlib
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from packages.contracts.errors import AppError, ErrorCode

DEFAULT_LOCK_PREFIX = "task_lock:"
DEFAULT_FENCE_PREFIX = "task_lock:fence:"
DEFAULT_LEASE_TTL_SECONDS = 30.0
DEFAULT_RENEW_INTERVAL_SECONDS = 10.0

_RENEW_LUA = (
    'if redis.call("get", KEYS[1]) == ARGV[1] then '
    'return redis.call("pexpire", KEYS[1], tonumber(ARGV[2])) end return 0'
)
_RELEASE_LUA = (
    'if redis.call("get", KEYS[1]) == ARGV[1] then '
    'return redis.call("del", KEYS[1]) end return 0'
)


@runtime_checkable
class AsyncLockRedis(Protocol):
    """Minimal async Redis protocol required for fenced distributed locks."""

    async def set(
        self, name: str, value: str, *, px: int | None = None, nx: bool = False
    ) -> Any: ...
    async def get(self, name: str) -> Any: ...
    async def incr(self, name: str) -> int: ...
    async def delete(self, *names: str) -> int: ...
    async def pexpire(self, name: str, time: int) -> Any: ...


@dataclass(frozen=True, slots=True)
class TaskLease:
    """Active distributed lease held by a worker for a single task."""

    task_id: str
    lock_key: str
    owner_id: str
    fencing_token: int
    lease_value: str
    ttl_ms: int


def _decode_opt(value: Any) -> str | None:
    if value is None:
        return None
    return value.decode("utf-8") if isinstance(value, bytes) else str(value)


class TaskLockManager:
    """Manages fenced Redis task leases with atomic renew/release scripts."""

    def __init__(
        self,
        redis_client: AsyncLockRedis,
        *,
        lock_prefix: str = DEFAULT_LOCK_PREFIX,
        fence_prefix: str = DEFAULT_FENCE_PREFIX,
        lease_ttl_seconds: float = DEFAULT_LEASE_TTL_SECONDS,
        renew_interval_seconds: float = DEFAULT_RENEW_INTERVAL_SECONDS,
    ) -> None:
        if lease_ttl_seconds <= 0 or renew_interval_seconds <= 0:
            raise ValueError(
                "lease_ttl_seconds and renew_interval_seconds must be positive"
            )
        self._redis = redis_client
        self._lock_prefix = lock_prefix
        self._fence_prefix = fence_prefix
        self._lease_ttl_seconds = lease_ttl_seconds
        self._renew_interval_seconds = renew_interval_seconds

    def lock_key(self, task_id: str) -> str:
        """Compute Redis key holding the active lease for task_id."""
        cleaned = task_id.strip()
        if not cleaned:
            raise ValueError("task_id must not be empty")
        return f"{self._lock_prefix}{cleaned}"

    def fence_key(self, task_id: str) -> str:
        """Compute Redis counter key generating monotonic fencing tokens."""
        cleaned = task_id.strip()
        if not cleaned:
            raise ValueError("task_id must not be empty")
        return f"{self._fence_prefix}{cleaned}"

    async def acquire(
        self,
        task_id: str,
        *,
        worker_id: str | None = None,
        ttl_seconds: float | None = None,
    ) -> TaskLease | None:
        """Acquire an exclusive fenced lease for task_id, or return None if locked."""
        ttl = ttl_seconds if ttl_seconds is not None else self._lease_ttl_seconds
        if ttl <= 0:
            raise ValueError("ttl_seconds must be positive")
        ttl_ms = max(1, int(ttl * 1000))
        owner = worker_id or uuid.uuid4().hex
        key = self.lock_key(task_id)
        token = int(await self._redis.incr(self.fence_key(task_id)))
        lease_value = f"{token}:{owner}"
        if not await self._redis.set(key, lease_value, px=ttl_ms, nx=True):
            return None
        return TaskLease(task_id, key, owner, token, lease_value, ttl_ms)

    async def renew(
        self, lease: TaskLease, *, ttl_seconds: float | None = None
    ) -> bool:
        """Extend lease TTL only if lease_value still matches the lock holder."""
        ttl_ms = (
            lease.ttl_ms if ttl_seconds is None else max(1, int(ttl_seconds * 1000))
        )
        eval_fn = getattr(self._redis, "eval", None)
        if callable(eval_fn):
            res = await eval_fn(
                _RENEW_LUA, 1, lease.lock_key, lease.lease_value, str(ttl_ms)
            )
            return bool(int(res))
        if _decode_opt(await self._redis.get(lease.lock_key)) != lease.lease_value:
            return False
        return bool(await self._redis.pexpire(lease.lock_key, ttl_ms))

    async def release(self, lease: TaskLease) -> bool:
        """Release the lock only if lease_value still owns it."""
        eval_fn = getattr(self._redis, "eval", None)
        if callable(eval_fn):
            res = await eval_fn(_RELEASE_LUA, 1, lease.lock_key, lease.lease_value)
            return bool(int(res))
        if _decode_opt(await self._redis.get(lease.lock_key)) != lease.lease_value:
            return False
        return int(await self._redis.delete(lease.lock_key)) > 0

    async def current_fencing_token(self, task_id: str) -> int | None:
        """Inspect active fencing token stored on lock_key, if currently locked."""
        raw = _decode_opt(await self._redis.get(self.lock_key(task_id)))
        if not raw or ":" not in raw:
            return None
        prefix, _owner = raw.split(":", 1)
        return int(prefix) if prefix.isdigit() else None

    @asynccontextmanager
    async def hold(
        self,
        task_id: str,
        *,
        worker_id: str | None = None,
        ttl_seconds: float | None = None,
        auto_renew: bool = True,
        on_lost: Callable[[TaskLease], Awaitable[None] | None] | None = None,
    ) -> AsyncIterator[TaskLease]:
        """Acquire a lease, keep it renewed in background, and release on exit."""
        lease = await self.acquire(
            task_id, worker_id=worker_id, ttl_seconds=ttl_seconds
        )
        if lease is None:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                f"Task {task_id} is already locked by another worker.",
                details={"task_id": task_id},
            )

        stop_event = asyncio.Event()
        renew_task: asyncio.Task[None] | None = None
        if auto_renew:
            effective_ttl = lease.ttl_ms / 1000.0
            interval = min(self._renew_interval_seconds, max(0.05, effective_ttl / 3.0))

            async def _renew_loop() -> None:
                while not stop_event.is_set():
                    try:
                        await asyncio.wait_for(stop_event.wait(), timeout=interval)
                        break
                    except TimeoutError:
                        if not await self.renew(lease, ttl_seconds=effective_ttl):
                            if on_lost is not None:
                                res = on_lost(lease)
                                if asyncio.iscoroutine(res):
                                    await res
                            break

            renew_task = asyncio.create_task(_renew_loop())

        try:
            yield lease
        finally:
            stop_event.set()
            if renew_task is not None:
                renew_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await renew_task
            await self.release(lease)


__all__ = [
    "AsyncLockRedis",
    "DEFAULT_FENCE_PREFIX",
    "DEFAULT_LEASE_TTL_SECONDS",
    "DEFAULT_LOCK_PREFIX",
    "DEFAULT_RENEW_INTERVAL_SECONDS",
    "TaskLease",
    "TaskLockManager",
]
