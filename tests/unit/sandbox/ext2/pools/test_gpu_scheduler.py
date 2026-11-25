"""Tests for GPU scheduler stuck-job cancellation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from packages.sandbox.ext2.pools.gpu_scheduler import GpuJob, GpuScheduler, GpuSlot


def test_stuck_gpu_job_is_cancelled_and_slot_freed() -> None:
    scheduler = GpuScheduler([GpuSlot(slot_id="gpu-0", gpu_type="A10G")])
    j1 = GpuJob(
        job_id="job-1",
        task_id="task-1",
        budget_usd=Decimal("2.00"),
        max_runtime_seconds=120,
    )
    j2 = GpuJob(
        job_id="job-2",
        task_id="task-2",
        budget_usd=Decimal("2.00"),
        max_runtime_seconds=120,
    )
    scheduler.submit(j1)
    scheduler.submit(j2)

    t0 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=UTC)
    assert scheduler.dispatch(now=t0) == [("job-1", "gpu-0")]

    cancelled = scheduler.cancel_stuck_jobs(now=t0 + timedelta(seconds=125))
    assert cancelled == ["job-1"]
    assert scheduler.get_job("job-1").status == "cancelled"
    # Freed slot can immediately pick up the next queued job.
    assert scheduler.dispatch(now=t0 + timedelta(seconds=126)) == [("job-2", "gpu-0")]
