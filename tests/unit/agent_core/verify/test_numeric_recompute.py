"""Unit tests for numeric_recompute."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.agent_core.verify.numeric_recompute import (
    evaluate_formula,
    recompute_checks_to_result,
    verify_formula,
    verify_percentage,
    verify_ratio,
    verify_sum,
)
from packages.contracts.verify import CheckOutcome


def test_verify_sum_percentage_ratio() -> None:
    s_ok = verify_sum(["10.50", "20.25", "9.25"], "40.00")
    s_bad = verify_sum([10, 20], 35)
    p_ok = verify_percentage(25, 200, "12.5")
    r_ok = verify_ratio(300, 100, 3)

    assert s_ok.passed is True
    assert s_bad.passed is False
    assert p_ok.passed is True
    assert r_ok.passed is True

    agg_ok = recompute_checks_to_result([s_ok, p_ok, r_ok])
    assert agg_ok.outcome == CheckOutcome.pass_

    agg_bad = recompute_checks_to_result([s_ok, s_bad])
    assert agg_bad.outcome == CheckOutcome.fail


def test_safe_ast_formula_evaluator() -> None:
    cells: dict[str, int | str] = {"A1": 10, "A2": 20, "A3": 30, "B1": "5.5"}
    assert evaluate_formula("=SUM(A1:A3)", cells) == Decimal("60")
    assert evaluate_formula("=AVERAGE(A1:A3)", cells) == Decimal("20")
    assert evaluate_formula("=(A2 + B1) * 2 - MIN(A1, A3)", cells) == Decimal("41.0")
    assert evaluate_formula("=MAX(A1:A3) / COUNT(A1:A3)", cells) == Decimal("10")

    chk = verify_formula("=SUM(A1:A3)", 60, cells=cells)
    assert chk.passed is True

    chk_mismatch = verify_formula("=SUM(A1:A3)", 99, cells=cells)
    assert chk_mismatch.passed is False


def test_formula_rejects_unsafe_ast_and_div_zero() -> None:
    with pytest.raises(ValueError):
        evaluate_formula("__import__('os').system('echo hi')")
    with pytest.raises(ValueError):
        evaluate_formula("=EXEC('1+1')")

    div_zero = verify_formula("=10 / 0", 0)
    assert div_zero.passed is False
    assert "Division by zero" in div_zero.reason
