"""Tests for long-running background process lifecycle."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.sandbox.ext2.services.long_running import LongRunningManager


def test_all_processes_shut_down_on_task_completion() -> None:
    t0 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=UTC)
    mgr = LongRunningManager()
    mgr.start(task_id="task-run", command="npm run dev", port=5173, now=t0)
    mgr.start(task_id="task-run", command="postgres", port=5432, now=t0)
    mgr.start(task_id="other-task", command="uvicorn app:app", port=8000, now=t0)

    assert len(mgr.active_for_task("task-run")) == 2
    stopped = mgr.shutdown_task("task-run")
    assert stopped == 2
    assert mgr.active_for_task("task-run") == []
    assert len(mgr.active_for_task("other-task")) == 1

    # Expired TTL also stops remaining processes.
    expired = mgr.reap_expired(now=t0 + timedelta(seconds=2000))
    assert len(expired) == 1
    assert mgr.active_for_task("other-task") == []
