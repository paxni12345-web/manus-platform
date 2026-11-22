"""Ordered JobRun query service for schedule execution history.

Callers: ScheduleService, API schedules router, and unit tests.
Constraints: Always returns runs ordered newest-first by fired_at.
"""

from __future__ import annotations

from packages.contracts.schedule import JobRun, JobRunStatus


class RunHistoryService:
    """In-memory or repository-backed ordered JobRun history queries."""

    def __init__(self) -> None:
        self._runs: dict[str, list[JobRun]] = {}

    def record(self, run: JobRun) -> None:
        """Record a JobRun idempotently by (schedule_id, fired_at)."""
        bucket = self._runs.setdefault(run.schedule_id, [])
        for existing in bucket:
            if existing.fired_at == run.fired_at:
                return
        bucket.append(run)

    def list_runs(
        self,
        schedule_id: str,
        *,
        status: JobRunStatus | None = None,
        limit: int = 50,
    ) -> list[JobRun]:
        """Return JobRuns for schedule_id ordered newest-first."""
        runs = self._runs.get(schedule_id, [])
        if status is not None:
            runs = [r for r in runs if r.status == status]
        ordered = sorted(runs, key=lambda r: r.fired_at, reverse=True)
        return ordered[: max(1, limit)]


__all__ = ["RunHistoryService"]
