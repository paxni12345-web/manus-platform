"""Redis leader-locked scheduler loop running SchedulerRunner ticks.

Callers: apps/worker/main.py and unit tests.
Constraints: Only the leader holding the Redis lease executes scheduler ticks.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from packages.contracts.schedule import JobRun
from packages.scheduler.runner import SchedulerRunner


@runtime_checkable
class LeaderLockPort(Protocol):
    """Minimal Redis-compatible distributed lease interface."""

    async def set(
        self, name: str, value: str, *, nx: bool = False, ex: int | None = None
    ) -> Any: ...

    async def get(self, name: str) -> Any: ...

    async def expire(self, name: str, time: int) -> Any: ...


class SchedulerLoop:
    """Runs SchedulerRunner.tick() only when holding the distributed leader lock."""

    def __init__(
        self,
        *,
        runner: SchedulerRunner,
        lock_client: LeaderLockPort,
        instance_id: str,
        lock_key: str = "manus:scheduler:leader",
        lease_ttl_s: int = 30,
        poll_interval_s: float = 1.0,
    ) -> None:
        self._runner = runner
        self._lock = lock_client
        self._instance_id = instance_id
        self._lock_key = lock_key
        self._lease_ttl_s = max(5, lease_ttl_s)
        self._poll_interval_s = max(0.05, poll_interval_s)
        self._stop_event = asyncio.Event()

    async def try_acquire_or_renew(self) -> bool:
        """Acquire leader lock if free, or renew TTL if already held."""
        acquired = await self._lock.set(
            self._lock_key, self._instance_id, nx=True, ex=self._lease_ttl_s
        )
        if acquired:
            return True
        holder = await self._lock.get(self._lock_key)
        holder_str = holder.decode("utf-8") if isinstance(holder, bytes) else holder
        if holder_str == self._instance_id:
            await self._lock.expire(self._lock_key, self._lease_ttl_s)
            return True
        return False

    async def run_once(self, *, now: datetime | None = None) -> list[JobRun]:
        """Run one tick if this instance holds the leader lock."""
        if not await self.try_acquire_or_renew():
            return []
        return await self._runner.tick(now=now)

    def stop(self) -> None:
        """Signal the loop to exit cleanly."""
        self._stop_event.set()

    async def run_forever(self) -> None:
        """Poll for leader lease and execute scheduler ticks until stopped."""
        while not self._stop_event.is_set():
            await self.run_once()
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(), timeout=self._poll_interval_s
                )
            except TimeoutError:
                continue


__all__ = ["LeaderLockPort", "SchedulerLoop"]
