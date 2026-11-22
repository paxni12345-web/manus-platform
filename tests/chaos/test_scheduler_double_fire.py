"""Chaos test: scheduler leader failover never double-fires the same slot."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from apps.worker.scheduler_loop import SchedulerLoop
from packages.contracts.common import TaskId, new_task_id, new_ulid
from packages.contracts.schedule import Schedule, ScheduleKind
from packages.scheduler.runner import SchedulerRunner


class _FailingOverLock:
    def __init__(self) -> None:
        self.holder: str | None = None

    async def set(
        self, name: str, value: str, *, nx: bool = False, ex: int | None = None
    ) -> bool:
        _ = (name, ex)
        if nx and self.holder is not None:
            return False
        self.holder = value
        return True

    async def get(self, name: str) -> str | None:
        _ = name
        return self.holder

    async def expire(self, name: str, time: int) -> bool:
        _ = (name, time)
        return self.holder is not None


class _IdempotentStore:
    def __init__(self, sched: Schedule) -> None:
        self._sched = sched
        self._claimed = False

    async def claim_due(self, now: datetime, limit: int = 50) -> list[Schedule]:
        _ = (now, limit)
        if self._claimed:
            return []
        self._claimed = True
        return [self._sched]

    async def advance_next_run(
        self, schedule_id: str, next_run_at: datetime | None
    ) -> None:
        _ = (schedule_id, next_run_at)

    async def pause_schedule(self, schedule_id: str) -> None:
        _ = schedule_id


class _Creator:
    def __init__(self) -> None:
        self.total = 0

    async def create_scheduled_task(
        self, schedule: Schedule, fired_at: datetime
    ) -> TaskId:
        _ = (schedule, fired_at)
        self.total += 1
        return new_task_id()


@pytest.mark.chaos
async def test_scheduler_failover_does_not_double_fire() -> None:
    sched = Schedule(
        id=new_ulid(),
        owner_id=new_ulid(),
        prompt="Hourly sync",
        kind=ScheduleKind.interval,
        expr="1h",
    )
    lock = _FailingOverLock()
    store = _IdempotentStore(sched)
    creator = _Creator()
    now = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)

    loop1 = SchedulerLoop(
        runner=SchedulerRunner(store=store, task_creator=creator),
        lock_client=lock,
        instance_id="node-1",
    )
    loop2 = SchedulerLoop(
        runner=SchedulerRunner(store=store, task_creator=creator),
        lock_client=lock,
        instance_id="node-2",
    )

    assert len(await loop1.run_once(now=now)) == 1
    lock.holder = None
    assert await loop2.run_once(now=now) == []
    assert creator.total == 1
