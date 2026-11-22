"""Unit tests for packages/agent_core/learning/regression_guard.py."""

from __future__ import annotations

from packages.agent_core.learning.regression_guard import check_eval_regression


def test_regression_guard_blocks_score_drop() -> None:
    blocked = check_eval_regression(0.90, 0.82, max_drop=0.03)
    assert blocked.allowed is False
    assert blocked.delta < 0

    ok = check_eval_regression(0.90, 0.89, max_drop=0.03)
    assert ok.allowed is True
