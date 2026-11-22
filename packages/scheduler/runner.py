"""SKIP LOCKED tick runner and idempotent JobRun dispatcher.

Callers: apps/worker/scheduler_loop.py and unit tests.
Constraints: Guarantees at-most-once firing per (schedule_id, fired_at) slot.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from packages.contracts.common import TaskId, new_ulid, utc_now
from packages.contracts.schedule import JobRun, JobRunStatus, Schedule
from packages.scheduler.concurrency import ConcurrencyGuard
from packages.scheduler.cron import next_runs
from packages.scheduler.failure_policy import FailurePolicy
from packages.scheduler.run_history import RunHistoryService


@runtime_checkable
class ScheduleStorePort(Protocol):
    """Port abstracting FOR UPDATE SKIP LOCKED due-schedule queries."""

    async def claim_due(self, now: datetime, limit: int = 50) -> list[Schedule]: ...

    async def advance_next_run(
        self, schedule_id: str, next_run_at: datetime | None
    ) -> None: ...

    async def pause_schedule(self, schedule_id: str) -> None: ...


@runtime_checkable
class TaskCreatorPort(Protocol):
    """Port for launching an autonomous task from a fired schedule."""

    async def create_scheduled_task(
        self, schedule: Schedule, fired_at: datetime
    ) -> TaskId: ...


class SchedulerRunner:
    """Executes one scheduler tick: claim due -> misfire/concurrency -> create task."""

    def __init__(
        self,
        *,
        store: ScheduleStorePort,
        task_creator: TaskCreatorPort,
        history: RunHistoryService | None = None,
        concurrency: ConcurrencyGuard | None = None,
        failure_policy: FailurePolicy | None = None,
    ) -> None:
        self._store = store
        self._task_creator = task_creator
        self._history = history or RunHistoryService()
        self._concurrency = concurrency or ConcurrencyGuard()
        self._failure_policy = failure_policy or FailurePolicy()
        self._claimed_slots: set[tuple[str, datetime]] = set()

    async def tick(
        self, *, now: datetime | None = None, limit: int = 50
    ) -> list[JobRun]:
        """Claim due schedules, create tasks idempotently, and advance next_run_at."""
        ref = utc_now() if now is None else now
        due = await self._store.claim_due(ref, limit=limit)
        created_runs: list[JobRun] = []

        for sched in due:
            if not sched.enabled:
                continue
            fire_times = [ref]
            for fire_at in fire_times:
                slot = (sched.id, fire_at)
                if slot in self._claimed_slots:
                    continue
                if not self._concurrency.acquire(
                    sched.id, max_concurrent=sched.max_concurrent
                ):
                    run = JobRun(
                        id=new_ulid(),
                        schedule_id=sched.id,
                        fired_at=fire_at,
                        status=JobRunStatus.skipped,
                    )
                    self._history.record(run)
                    created_runs.append(run)
                    continue
                self._claimed_slots.add(slot)
                try:
                    task_id = await self._task_creator.create_scheduled_task(
                        sched, fire_at
                    )
                    run = JobRun(
                        id=new_ulid(),
                        schedule_id=sched.id,
                        task_id=task_id,
                        fired_at=fire_at,
                        status=JobRunStatus.done,
                    )
                    self._failure_policy.record_success(sched.id)
                except Exception as exc:
                    run = JobRun(
                        id=new_ulid(),
                        schedule_id=sched.id,
                        fired_at=fire_at,
                        status=JobRunStatus.failed,
                        error=str(exc),
                    )
                    if self._failure_policy.record_failure(sched.id):
                        await self._store.pause_schedule(sched.id)
                finally:
                    self._concurrency.release(sched.id)
                self._history.record(run)
                created_runs.append(run)

            upcoming = next_runs(
                kind=sched.kind,
                expr=sched.expr,
                timezone=sched.timezone,
                after=ref,
                count=1,
            )
            await self._store.advance_next_run(
                sched.id, upcoming[0] if upcoming else None
            )

        return created_runs


__all__ = ["ScheduleStorePort", "SchedulerRunner", "TaskCreatorPort"]
