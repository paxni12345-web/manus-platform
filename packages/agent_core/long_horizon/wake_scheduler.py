"""Wake scheduler for sleeping long-horizon tasks without holding worker/sandbox.

Callers: agent_core/long_horizon/__init__.py, apps/worker/wake_worker.py.
Constraints: Marks sandbox_released=True and worker_released=True on sleep.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(slots=True)
class SleepRecord:
    """State of a sleeping long-horizon task awaiting a wake time or event."""

    task_id: str
    wake_at: datetime
    reason: str
    wake_event: str | None = None
    sandbox_released: bool = True
    worker_released: bool = True
    woken: bool = False


class WakeScheduler:
    """Schedule sleeping tasks and yield tasks due for wakeup."""

    def __init__(self) -> None:
        self._sleeping: dict[str, SleepRecord] = {}

    def sleep_task(
        self,
        task_id: str,
        *,
        wake_at: datetime,
        reason: str,
        wake_event: str | None = None,
    ) -> SleepRecord:
        """Put task_id to sleep, releasing its worker and sandbox resources."""
        rec = SleepRecord(
            task_id=task_id,
            wake_at=wake_at.astimezone(UTC),
            reason=reason,
            wake_event=wake_event,
            sandbox_released=True,
            worker_released=True,
            woken=False,
        )
        self._sleeping[task_id] = rec
        return rec

    def due_tasks(self, *, now: datetime | None = None) -> list[SleepRecord]:
        """Return and mark woken all sleeping tasks whose wake_at <= now."""
        ref = (now or datetime.now(UTC)).astimezone(UTC)
        due: list[SleepRecord] = []
        for rec in self._sleeping.values():
            if not rec.woken and rec.wake_at <= ref:
                rec.woken = True
                due.append(rec)
        return due

    def wake_by_event(self, event_name: str) -> list[SleepRecord]:
        """Wake sleeping tasks waiting on event_name."""
        woken: list[SleepRecord] = []
        for rec in self._sleeping.values():
            if not rec.woken and rec.wake_event == event_name:
                rec.woken = True
                woken.append(rec)
        return woken
