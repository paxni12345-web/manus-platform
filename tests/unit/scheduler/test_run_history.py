"""Unit tests for ordered RunHistoryService."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.contracts.common import new_ulid
from packages.contracts.schedule import JobRun, JobRunStatus
from packages.scheduler.run_history import RunHistoryService


def test_run_history_orders_newest_first_and_dedupes() -> None:
    svc = RunHistoryService()
    sid = new_ulid()
    t0 = datetime(2026, 11, 21, 9, 0, tzinfo=UTC)
    r1 = JobRun(id=new_ulid(), schedule_id=sid, fired_at=t0, status=JobRunStatus.done)
    r2 = JobRun(
        id=new_ulid(),
        schedule_id=sid,
        fired_at=t0 + timedelta(minutes=5),
        status=JobRunStatus.failed,
    )
    svc.record(r1)
    svc.record(r1)  # duplicate ignored
    svc.record(r2)

    runs = svc.list_runs(sid)
    assert [r.id for r in runs] == [r2.id, r1.id]
    assert [r.id for r in svc.list_runs(sid, status=JobRunStatus.done)] == [r1.id]
