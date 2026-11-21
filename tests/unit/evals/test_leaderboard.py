"""Unit tests for evals/leaderboard.py."""

from __future__ import annotations

from pathlib import Path

from evals.leaderboard import compare_entries, load_leaderboard, record_run
from evals.report import TaskEvalResult, build_eval_report


def test_leaderboard_record_load_and_compare(tmp_path: Path) -> None:
    """Records multiple runs to JSON, reloads them, and computes deltas."""
    lb_path = tmp_path / "leaderboard.json"
    r1 = build_eval_report(
        [
            TaskEvalResult(task_id="E001", passed=True, score=1.0, spent_usd=0.2),
            TaskEvalResult(task_id="E002", passed=False, score=0.0, spent_usd=0.2),
        ]
    )
    r2 = build_eval_report(
        [
            TaskEvalResult(task_id="E001", passed=True, score=1.0, spent_usd=0.1),
            TaskEvalResult(task_id="E002", passed=True, score=1.0, spent_usd=0.1),
        ]
    )
    e1 = record_run(
        lb_path, r1, run_id="r1", commit="abc111", prompt_version="v1", model="sonnet"
    )
    e2 = record_run(
        lb_path, r2, run_id="r2", commit="abc222", prompt_version="v2", model="sonnet"
    )

    loaded = load_leaderboard(lb_path)
    assert len(loaded) == 2
    diff = compare_entries(e1, e2)
    assert diff.pass_rate_delta == 0.5
    assert diff.avg_cost_delta_usd == -0.1
