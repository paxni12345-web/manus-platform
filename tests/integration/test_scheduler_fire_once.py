"""Integration test: scheduler fires once per due slot across concurrent ticks."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

from packages.contracts.common import TaskId, new_task_id, new_ulid
from packages.contracts.schedule import Schedule, ScheduleKind
from packages.scheduler.runner import SchedulerRunner


class _SharedStore:
    def __init__(self, sched: Schedule) -> None:
        self._sched = sched
        self._claimed = False
        self._lock = asyncio.Lock()

    async def claim_due(self, now: datetime, limit: int = 50) -> list[Schedule]:
        _ = (now, limit)
        async with self._lock:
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


class _CountingCreator:
    def __init__(self) -> None:
        self.count = 0

    async def create_scheduled_task(
        self, schedule: Schedule, fired_at: datetime
    ) -> TaskId:
        _ = (schedule, fired_at)
        self.count += 1
        return new_task_id()


@pytest.mark.integration
async def test_scheduler_fires_once_under_concurrent_runners() -> None:
    sched = Schedule(
        id=new_ulid(),
        owner_id=new_ulid(),
        prompt="Run daily report",
        kind=ScheduleKind.interval,
        expr="10m",
    )
    store = _SharedStore(sched)
    creator = _CountingCreator()
    r1 = SchedulerRunner(store=store, task_creator=creator)
    r2 = SchedulerRunner(store=store, task_creator=creator)
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)

    res1, res2 = await asyncio.gather(r1.tick(now=now), r2.tick(now=now))
    assert len(res1) + len(res2) == 1
    assert creator.count == 1
