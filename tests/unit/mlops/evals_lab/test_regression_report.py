"""Unit tests for regression report threshold checks."""

from __future__ import annotations

from packages.mlops.evals_lab.regression_report import build_regression_report


def test_regression_above_threshold_fails() -> None:
    report = build_regression_report(
        baseline_ref="v1.0",
        candidate_ref="v1.1",
        baseline_metrics={"web": 0.90, "code": 0.85, "latency_ms": 100.0},
        candidate_metrics={"web": 0.84, "code": 0.86, "latency_ms": 95.0},
        max_allowed_drop=0.02,
        lower_is_better=frozenset({"latency_ms"}),
    )
    assert report.passed is False
    assert report.regressed_metrics == ("web",)


def test_regression_within_threshold_passes() -> None:
    report = build_regression_report(
        baseline_ref="v1.0",
        candidate_ref="v1.1",
        baseline_metrics={"web": 0.90, "code": 0.85},
        candidate_metrics={"web": 0.89, "code": 0.87},
        max_allowed_drop=0.02,
    )
    assert report.passed is True
    assert report.regressed_metrics == ()
