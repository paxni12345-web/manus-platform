"""Unit tests for numbers_recompute checker."""

from __future__ import annotations

import pytest

from packages.agent_core.verify.checker_registry import CheckerProtocol
from packages.agent_core.verify.checkers.numbers_recompute.checker import (
    NumbersRecomputeChecker,
)
from packages.contracts.verify import CheckOutcome, CriteriaItem


def _criterion(params: dict[str, object]) -> CriteriaItem:
    return CriteriaItem(
        id="c_num",
        text="Numbers recompute accurately",
        checker="numbers_recompute",
        params=params,
    )


@pytest.mark.unit
async def test_numbers_recompute_passes_sum_percentage_and_formula() -> None:
    checker = NumbersRecomputeChecker()
    assert isinstance(checker, CheckerProtocol)
    assert checker.meta.id == "numbers_recompute"

    res1 = await checker.check(
        _criterion(
            {
                "checks": [
                    {
                        "op": "sum",
                        "label": "q1_total",
                        "values": ["100.50", "200.25"],
                        "expected": "300.75",
                    },
                    {
                        "op": "percentage",
                        "label": "margin",
                        "part": "25",
                        "total": "200",
                        "expected": "12.5",
                    },
                ]
            }
        ),
        [],
    )
    assert res1.outcome == CheckOutcome.pass_

    res2 = await checker.check(
        _criterion(
            {
                "checks": [
                    {
                        "op": "formula",
                        "label": "net",
                        "formula": "=SUM(A1:A2) - B1",
                        "cells": {"A1": 500, "A2": 300, "B1": 150},
                        "expected": 650,
                    }
                ]
            }
        ),
        [],
    )
    assert res2.outcome == CheckOutcome.pass_


@pytest.mark.unit
async def test_numbers_recompute_fails_mismatch_and_zero_division() -> None:
    checker = NumbersRecomputeChecker()

    res_mismatch = await checker.check(
        _criterion(
            {
                "checks": [
                    {
                        "op": "sum",
                        "label": "total_sales",
                        "values": [100, 200],
                        "expected": 350,
                    }
                ]
            }
        ),
        [],
    )
    assert res_mismatch.outcome == CheckOutcome.fail
    assert res_mismatch.location == "calc:total_sales"

    res_zero = await checker.check(
        _criterion(
            {
                "checks": [
                    {
                        "op": "ratio",
                        "label": "roi",
                        "numerator": 100,
                        "denominator": 0,
                        "expected": 0,
                    }
                ]
            }
        ),
        [],
    )
    assert res_zero.outcome == CheckOutcome.fail
    assert res_zero.location == "calc:roi"
