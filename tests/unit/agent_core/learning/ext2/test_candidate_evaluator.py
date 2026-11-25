"""Unit tests for candidate_evaluator blocking non-improving candidates."""

from __future__ import annotations

from packages.agent_core.learning.ext2.candidate_evaluator import evaluate_candidate


def test_candidate_not_better_than_baseline_is_rejected() -> None:
    equal = evaluate_candidate(
        baseline_scores=[0.8, 0.8],
        candidate_scores=[0.8, 0.8],
    )
    assert equal.passed is False
    assert equal.eval_delta == 0.0

    worse = evaluate_candidate(
        baseline_scores=[0.9, 0.8],
        candidate_scores=[0.7, 0.8],
    )
    assert worse.passed is False
    assert worse.eval_delta < 0

    better = evaluate_candidate(
        baseline_scores=[0.7, 0.8],
        candidate_scores=[0.9, 0.9],
    )
    assert better.passed is True
    assert better.eval_delta > 0
