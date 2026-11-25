"""Time-sliced, budget-bounded GPU scheduler with stuck-job cancellation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from packages.contracts.common import Money, utc_now


@dataclass(slots=True)
class GpuJob:
    """Queued or running GPU workload with budget and timeout limits."""

    job_id: str
    task_id: str
    budget_usd: Money
    spent_usd: Money = Decimal("0.000000")
    max_runtime_seconds: int = 300
    started_at: datetime | None = None
    status: str = "queued"


@dataclass(slots=True)
class GpuSlot:
    """Physical or time-sliced GPU device slot."""

    slot_id: str
    gpu_type: str
    current_job_id: str | None = None
    history: list[str] = field(default_factory=list)


class GpuScheduler:
    """Schedule GPU jobs fairly across slots and cancel stuck or over-budget jobs."""

    def __init__(self, slots: list[GpuSlot]) -> None:
        self._slots: dict[str, GpuSlot] = {s.slot_id: s for s in slots}
        self._jobs: dict[str, GpuJob] = {}
        self._queue: list[str] = []

    def submit(self, job: GpuJob) -> None:
        """Enqueue a GPU job."""
        self._jobs[job.job_id] = job
        self._queue.append(job.job_id)

    def dispatch(self, *, now: datetime | None = None) -> list[tuple[str, str]]:
        """Assign queued jobs to free GPU slots. Returns (job_id, slot_id) pairs."""
        current = _utc(now)
        assigned: list[tuple[str, str]] = []
        for slot in self._slots.values():
            if slot.current_job_id is not None:
                continue
            while self._queue:
                job_id = self._queue.pop(0)
                job = self._jobs[job_id]
                if job.status != "queued":
                    continue
                job.status = "running"
                job.started_at = current
                slot.current_job_id = job_id
                slot.history.append(job_id)
                assigned.append((job_id, slot.slot_id))
                break
        return assigned

    def cancel_stuck_jobs(self, *, now: datetime | None = None) -> list[str]:
        """Cancel running jobs that exceeded max_runtime_seconds or budget_usd."""
        current = _utc(now)
        cancelled: list[str] = []
        for slot in self._slots.values():
            job_id = slot.current_job_id
            if job_id is None:
                continue
            job = self._jobs[job_id]
            timed_out = (
                job.started_at is not None
                and current - job.started_at
                >= timedelta(seconds=job.max_runtime_seconds)
            )
            over_budget = job.spent_usd > job.budget_usd
            if timed_out or over_budget:
                job.status = "cancelled"
                slot.current_job_id = None
                cancelled.append(job_id)
        return cancelled

    def complete_job(self, job_id: str) -> None:
        """Mark a running job completed and free its slot."""
        job = self._jobs[job_id]
        job.status = "completed"
        for slot in self._slots.values():
            if slot.current_job_id == job_id:
                slot.current_job_id = None

    def get_job(self, job_id: str) -> GpuJob:
        return self._jobs[job_id]


def _utc(value: datetime | None) -> datetime:
    dt = value or utc_now()
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
