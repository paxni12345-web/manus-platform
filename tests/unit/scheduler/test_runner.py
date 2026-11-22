"""Unit tests for SchedulerRunner SKIP LOCKED claiming and idempotency."""

from __future__ import annotations

from datetime import UTC, datetime

from packages.contracts.common import TaskId, new_task_id, new_ulid
from packages.contracts.schedule import JobRunStatus, Schedule, ScheduleKind
from packages.scheduler.runner import SchedulerRunner


class _FakeScheduleStore:
    def __init__(self, sched: Schedule) -> None:
        self._sched = sched
        self.claimed_once = False
        self.advanced: list[datetime | None] = []
        self.paused: list[str] = []

    async def claim_due(self, now: datetime, limit: int = 50) -> list[Schedule]:
        _ = (now, limit)
        if self.claimed_once:
            return []
        self.claimed_once = True
        return [self._sched]

    async def advance_next_run(
        self, schedule_id: str, next_run_at: datetime | None
    ) -> None:
        _ = schedule_id
        self.advanced.append(next_run_at)

    async def pause_schedule(self, schedule_id: str) -> None:
        self.paused.append(schedule_id)


class _FakeTaskCreator:
    def __init__(self) -> None:
        self.created: list[str] = []

    async def create_scheduled_task(
        self, schedule: Schedule, fired_at: datetime
    ) -> TaskId:
        _ = fired_at
        self.created.append(schedule.id)
        return new_task_id()


async def test_scheduler_runner_fires_once_per_slot_and_advances() -> None:
    sched = Schedule(
        id=new_ulid(),
        owner_id=new_ulid(),
        prompt="Check metrics",
        kind=ScheduleKind.interval,
        expr="10m",
    )
    store = _FakeScheduleStore(sched)
    creator = _FakeTaskCreator()
    runner = SchedulerRunner(store=store, task_creator=creator)
    now = datetime(2026, 11, 21, 10, 0, tzinfo=UTC)

    runs1 = await runner.tick(now=now)
    runs2 = await runner.tick(now=now)
    assert len(runs1) == 1
    assert runs1[0].status == JobRunStatus.done
    assert runs2 == []
    assert len(creator.created) == 1
    assert len(store.advanced) == 1
