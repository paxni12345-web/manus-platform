"""Unit tests for deterministic rule-based rewards."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.mlops.rewards.rule_rewards import (
    RuleRewardEngine,
    check_files,
    check_numeric_match,
    check_schema,
)


@pytest.mark.unit
def test_rule_rewards_are_deterministic_across_repeated_runs() -> None:
    def build_engine() -> RuleRewardEngine:
        engine = RuleRewardEngine()
        engine.add_check(
            "files",
            lambda: check_files({"out.txt": "ok\n"}, {"out.txt": "ok\n"}),
            weight=2.0,
        )
        engine.add_check(
            "metric",
            lambda: check_numeric_match(Decimal("3.14159"), 3.14159, abs_tol=1e-5),
            weight=1.0,
        )
        engine.add_check(
            "schema",
            lambda: check_schema({"id": "t1", "count": 3}, {"id": str, "count": int}),
            weight=1.0,
        )
        return engine

    results = [build_engine().evaluate() for _ in range(10)]
    first = results[0]
    assert first.passed is True
    assert first.score == 1.0
    assert all(r == first for r in results)


@pytest.mark.unit
def test_rule_rewards_partial_failures() -> None:
    res = check_files({"a.txt": "1"}, {"a.txt": "1", "b.txt": "2"})
    assert res.passed is False
    assert res.score == 0.5
    assert res.details["missing"] == ["b.txt"]

    num_fail = check_numeric_match(10.0, 10.5, abs_tol=0.1)
    assert num_fail.passed is False
    assert num_fail.score == 0.0

    schema_fail = check_schema({"id": 123}, {"id": str, "status": str})
    assert schema_fail.passed is False
    assert schema_fail.score == 0.0
    assert schema_fail.details["missing"] == ["status"]
    assert schema_fail.details["wrong_type"] == ["id"]
