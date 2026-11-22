"""Unit tests for evals/lab/ci_gate.py confidence-interval gating."""

from __future__ import annotations

from evals.lab.ci_gate import evaluate_ci_gate, evaluate_ci_gate_from_samples


def test_borderline_drop_is_marked_need_more_runs() -> None:
    res = evaluate_ci_gate(
        baseline_score=0.85,
        candidate_score=0.825,
        ci_half_width=0.03,
        max_regression=0.02,
    )
    assert res.decision == "need_more_runs"
    assert res.ci_low < -0.02 <= res.ci_high


def test_clear_pass_and_clear_fail() -> None:
    passed = evaluate_ci_gate(
        baseline_score=0.80,
        candidate_score=0.84,
        ci_half_width=0.01,
        max_regression=0.02,
    )
    assert passed.decision == "pass"

    failed = evaluate_ci_gate(
        baseline_score=0.80,
        candidate_score=0.72,
        ci_half_width=0.01,
        max_regression=0.02,
    )
    assert failed.decision == "fail"

    sampled = evaluate_ci_gate_from_samples(
        baseline_samples=[0.8, 0.82, 0.81],
        candidate_samples=[0.85, 0.86, 0.84],
    )
    assert sampled.decision == "pass"
