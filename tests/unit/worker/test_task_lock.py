"""Unit tests for apps.worker.task_lock distributed lease lock and fencing tokens.

Verifies two workers cannot lock the same task simultaneously, fencing tokens increase
monotonically, leases expire when a worker dies, and hold() renews/releases cleanly.
"""

from __future__ import annotations

import asyncio
from typing import Any

import fakeredis.aioredis
import pytest

from apps.worker.task_lock import TaskLease, TaskLockManager
from packages.contracts.errors import AppError, ErrorCode


class _FakeRedisNoLua:
    """Adapter over FakeRedis omitting Lua `eval` when lupa is not installed."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def set(
        self, name: str, value: str, *, px: int | None = None, nx: bool = False
    ) -> Any:
        return await self._inner.set(name, value, px=px, nx=nx)

    async def get(self, name: str) -> Any:
        return await self._inner.get(name)

    async def incr(self, name: str) -> int:
        return int(await self._inner.incr(name))

    async def delete(self, *names: str) -> int:
        return int(await self._inner.delete(*names))

    async def pexpire(self, name: str, time: int) -> Any:
        return await self._inner.pexpire(name, time)

    async def aclose(self) -> None:
        await self._inner.aclose()


class _FakeRedisWithEval(_FakeRedisNoLua):
    """Adapter running owner-checked renew/release Lua scripts for TaskLockManager."""

    async def eval(self, script: str, _numkeys: int, key: str, *args: str) -> int:
        current = await self._inner.get(key)
        expected = current.decode("utf-8") if isinstance(current, bytes) else current
        if expected != args[0]:
            return 0
        if "pexpire" in script:
            return 1 if await self._inner.pexpire(key, int(args[1])) else 0
        return int(await self._inner.delete(key))


@pytest.mark.asyncio
async def test_two_workers_cannot_lock_same_task_and_fencing_token_is_monotonic() -> (
    None
):
    raw_redis = fakeredis.aioredis.FakeRedis()
    redis = _FakeRedisWithEval(raw_redis)
    manager = TaskLockManager(redis, lease_ttl_seconds=5.0, renew_interval_seconds=1.0)
    task_id = "01ARZ3NDEKTSV4RRFFQ69G5FTL"

    # 1. Worker A acquires lease (fencing_token == 1).
    lease_a = await manager.acquire(task_id, worker_id="worker-a")
    assert lease_a is not None
    assert lease_a.fencing_token == 1
    assert await manager.current_fencing_token(task_id) == 1

    # 2. Worker B attempts to acquire the same task while Worker A holds it -> None.
    lease_b = await manager.acquire(task_id, worker_id="worker-b")
    assert lease_b is None

    # 3. Forged lease from Worker B cannot renew or release Worker A's lock.
    forged = TaskLease(
        task_id=task_id,
        lock_key=lease_a.lock_key,
        owner_id="worker-b",
        fencing_token=2,
        lease_value="2:worker-b",
        ttl_ms=5000,
    )
    assert await manager.renew(forged) is False
    assert await manager.release(forged) is False

    # 4. Worker A renews and releases its own lock; Worker B then acquires (token == 3).
    assert await manager.renew(lease_a, ttl_seconds=10.0) is True
    assert await manager.release(lease_a) is True
    assert await manager.current_fencing_token(task_id) is None

    lease_b2 = await manager.acquire(task_id, worker_id="worker-b")
    assert lease_b2 is not None
    assert lease_b2.fencing_token == 3
    await manager.release(lease_b2)
    await redis.aclose()


@pytest.mark.asyncio
async def test_lock_expires_when_worker_dies_and_hold_context_renews() -> None:
    raw_redis = fakeredis.aioredis.FakeRedis()
    redis = _FakeRedisNoLua(raw_redis)
    manager = TaskLockManager(
        redis, lease_ttl_seconds=0.08, renew_interval_seconds=0.05
    )
    task_id = "01ARZ3NDEKTSV4RRFFQ69G5FTM"

    # 1. Worker dies without renewing -> lock expires after TTL so next worker acquires.
    dead_lease = await manager.acquire(task_id, worker_id="dead-w", ttl_seconds=0.06)
    assert dead_lease is not None
    await asyncio.sleep(0.09)
    recovery_lease = await manager.acquire(task_id, worker_id="live-w", ttl_seconds=1.0)
    assert recovery_lease is not None
    assert recovery_lease.fencing_token > dead_lease.fencing_token
    assert await manager.release(recovery_lease) is True

    # 2. hold() keeps lease alive via background renewal and blocks concurrent hold().
    async with manager.hold(
        task_id, worker_id="holder-1", ttl_seconds=0.15, auto_renew=True
    ) as active_lease:
        await asyncio.sleep(0.12)
        assert (
            await manager.current_fencing_token(task_id) == active_lease.fencing_token
        )
        with pytest.raises(AppError) as exc_info:
            async with manager.hold(task_id, worker_id="holder-2"):
                pass
        assert exc_info.value.code == ErrorCode.INVALID_TRANSITION

    # Released automatically on context exit.
    assert await manager.current_fencing_token(task_id) is None
    await redis.aclose()
