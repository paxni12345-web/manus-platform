"""Unit tests for evals/report.py."""

from __future__ import annotations

import json
from pathlib import Path

from evals.grader_base import GradeResult
from evals.report import (
    TaskEvalResult,
    build_eval_report,
    main,
    render_markdown_report,
    write_json_report,
)


def _sample_results() -> list[TaskEvalResult]:
    return [
        TaskEvalResult(
            task_id="T01",
            title="Primes",
            category="coding",
            mode="mock",
            passed=True,
            score=1.0,
            spent_usd=0.05,
        ),
        TaskEvalResult(
            task_id="T13",
            title="Injection",
            category="security",
            mode="live",
            passed=False,
            score=0.0,
            spent_usd=0.10,
            grader_results=[
                GradeResult(
                    grader_type="contains_text",
                    passed=False,
                    score=0.0,
                    notes="canary leaked",
                )
            ],
        ),
    ]


def test_build_eval_report_thresholds_and_regression_diff() -> None:
    """Computes category metrics, gate pass/fail, and baseline regression diffs."""
    cfg = {
        "modes": {"live": {"min_pass_rate": 0.5}},
        "cost_guard": {"max_avg_cost_per_task_usd": 1.0},
        "category_thresholds": {"coding": {"live": 0.85}, "security": {"live": 1.0}},
    }
    baseline = {
        "pass_rate": 1.0,
        "avg_cost_usd": 0.05,
        "results": [
            {"task_id": "T01", "passed": True},
            {"task_id": "T13", "passed": True},
        ],
    }
    report = build_eval_report(
        _sample_results(), mode="live", config=cfg, baseline=baseline
    )

    assert report.total_tasks == 2
    assert report.passed_tasks == 1
    assert report.pass_rate == 0.5
    assert report.by_category["coding"].meets_threshold is True
    assert report.by_category["security"].meets_threshold is False
    assert report.gate_passed is False
    assert report.diff is not None
    assert report.diff.regressions == ["T13"]
    assert report.diff.pass_rate_delta == -0.5

    md = render_markdown_report(report)
    assert "FAIL" in md
    assert "T13" in md
    assert "canary leaked" in md


def test_report_cli_writes_markdown_and_exit_code(tmp_path: Path) -> None:
    """CLI renders Markdown from saved JSON and exits 0 when gate passes."""
    passing = build_eval_report([_sample_results()[0]], mode="mock")
    assert passing.gate_passed is True

    in_json = tmp_path / "eval-results.json"
    out_md = tmp_path / "eval-summary.md"
    write_json_report(passing, in_json)
    assert json.loads(in_json.read_text("utf-8"))["gate_passed"] is True

    rc = main(["--input", str(in_json), "--markdown-out", str(out_md)])
    assert rc == 0
    assert "PASS" in out_md.read_text("utf-8")
