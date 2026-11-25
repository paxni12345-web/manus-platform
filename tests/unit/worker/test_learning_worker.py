"""Unit tests for LearningWorker verifying crash-resume idempotency."""

from __future__ import annotations

import pytest

from apps.worker.learning_worker import LearningWorker
from packages.agent_core.learning.ext2.run_selector import RunCandidate


def test_learning_worker_resume_after_crash_does_not_duplicate_proposals() -> None:
    worker = LearningWorker()
    worker.consent.set_policy("user_1", enabled=True)

    runs = [
        RunCandidate(
            task_id="task_1",
            owner_id="user_1",
            status="completed",
            verifier_passed=True,
        ),
        RunCandidate(
            task_id="task_2",
            owner_id="user_1",
            status="completed",
            verifier_passed=True,
        ),
    ]
    traces = {
        "task_1": {
            "task_id": "task_1",
            "goal": "Generate daily summary",
            "steps": [{"action": "fetch_data", "tool": "sql_read", "outcome": "ok"}],
        },
        "task_2": {
            "task_id": "task_2",
            "goal": "Export monthly report",
            "steps": [{"action": "export_pdf", "tool": "docgen", "outcome": "ok"}],
        },
    }

    with pytest.raises(RuntimeError, match="Simulated worker crash"):
        worker.run_batch(runs=runs, traces_by_task=traces, simulate_crash_after=1)

    assert len(worker.review_queue.list_for_owner("user_1")) == 1

    # Resume with the same batch -> only task_2 proposed, no duplicate for task_1
    resumed = worker.run_batch(runs=runs, traces_by_task=traces)
    assert len(resumed) == 1
    assert resumed[0].source_runs == ["task_2"]

    all_queued = worker.review_queue.list_for_owner("user_1")
    assert len(all_queued) == 2
    assert {p.source_runs[0] for p in all_queued} == {"task_1", "task_2"}
