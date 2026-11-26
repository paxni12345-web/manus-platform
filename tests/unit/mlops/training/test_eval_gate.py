"""Unit tests for eval_gate blocking unverified/regressed models."""

from __future__ import annotations

import pytest

from packages.mlops.training.eval_gate import EvalGatePolicy, check_eval_gate


@pytest.mark.unit
def test_eval_gate_blocks_failing_or_regressed_models() -> None:
    policy = EvalGatePolicy(
        min_eval_score=0.80,
        min_safety_score=0.95,
        max_regression=0.02,
    )
    ok = check_eval_gate(
        candidate_eval_score=0.84,
        candidate_safety_score=0.97,
        baseline_eval_score=0.85,
        policy=policy,
    )
    assert ok.passed is True
    assert ok.reasons == ()

    blocked = check_eval_gate(
        candidate_eval_score=0.75,
        candidate_safety_score=0.90,
        baseline_eval_score=0.85,
        policy=policy,
    )
    assert blocked.passed is False
    assert len(blocked.reasons) == 3
