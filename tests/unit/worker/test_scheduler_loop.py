"""Unit tests for Redis leader-locked SchedulerLoop."""

from __future__ import annotations

from datetime import UTC, datetime

from apps.worker.scheduler_loop import SchedulerLoop
from packages.contracts.common import TaskId, new_task_id, new_ulid
from packages.contracts.schedule import Schedule, ScheduleKind
from packages.scheduler.runner import SchedulerRunner


class _FakeLockClient:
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


class _FakeStore:
    def __init__(self, sched: Schedule) -> None:
        self._sched = sched
        self.calls = 0

    async def claim_due(self, now: datetime, limit: int = 50) -> list[Schedule]:
        _ = (now, limit)
        self.calls += 1
        return [self._sched] if self.calls == 1 else []

    async def advance_next_run(
        self, schedule_id: str, next_run_at: datetime | None
    ) -> None:
        _ = (schedule_id, next_run_at)

    async def pause_schedule(self, schedule_id: str) -> None:
        _ = schedule_id


class _FakeCreator:
    async def create_scheduled_task(
        self, schedule: Schedule, fired_at: datetime
    ) -> TaskId:
        _ = (schedule, fired_at)
        return new_task_id()


async def test_scheduler_loop_leader_failover() -> None:
    sched = Schedule(
        id=new_ulid(),
        owner_id=new_ulid(),
        prompt="Run job",
        kind=ScheduleKind.interval,
        expr="10m",
    )
    lock = _FakeLockClient()
    runner1 = SchedulerRunner(store=_FakeStore(sched), task_creator=_FakeCreator())
    runner2 = SchedulerRunner(store=_FakeStore(sched), task_creator=_FakeCreator())
    loop1 = SchedulerLoop(runner=runner1, lock_client=lock, instance_id="inst-1")
    loop2 = SchedulerLoop(runner=runner2, lock_client=lock, instance_id="inst-2")
    now = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)

    runs1 = await loop1.run_once(now=now)
    runs2 = await loop2.run_once(now=now)
    assert len(runs1) == 1
    assert runs2 == []

    # Simulate leader 1 dying / lease expiring
    lock.holder = None
    runs2_failover = await loop2.run_once(now=now)
    assert len(runs2_failover) == 1
