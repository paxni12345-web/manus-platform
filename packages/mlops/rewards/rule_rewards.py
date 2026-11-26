"""Deterministic rule-based outcome verifiers for RL and evaluation."""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any


@dataclass(frozen=True, slots=True)
class RuleCheckResult:
    """Outcome of a single deterministic rule check or combined engine."""

    passed: bool
    score: float
    reason: str
    details: dict[str, Any] = field(default_factory=dict)


def check_files(
    actual_files: Mapping[str, str],
    expected_files: Mapping[str, str],
) -> RuleCheckResult:
    """Verify that every expected file exists with exact matching content."""
    missing = sorted(k for k in expected_files if k not in actual_files)
    mismatched = sorted(
        k
        for k in expected_files
        if k in actual_files and actual_files[k] != expected_files[k]
    )
    total = len(expected_files)
    if total == 0:
        return RuleCheckResult(passed=True, score=1.0, reason="no expected files")
    matched = total - len(missing) - len(mismatched)
    score = max(0.0, matched / total)
    passed = not missing and not mismatched
    reason = "all files matched" if passed else "file mismatch or missing"
    return RuleCheckResult(
        passed=passed,
        score=score,
        reason=reason,
        details={"missing": missing, "mismatched": mismatched},
    )


def check_numeric_match(
    actual: float | Decimal | int,
    expected: float | Decimal | int,
    *,
    abs_tol: float = 1e-6,
    rel_tol: float = 0.0,
) -> RuleCheckResult:
    """Verify that two numeric values match within deterministic tolerances."""
    actual_f = float(actual)
    expected_f = float(expected)
    if math.isnan(actual_f) or math.isnan(expected_f):
        return RuleCheckResult(
            passed=False,
            score=0.0,
            reason="nan value encountered",
            details={"actual": actual_f, "expected": expected_f},
        )
    passed = math.isclose(actual_f, expected_f, rel_tol=rel_tol, abs_tol=abs_tol)
    return RuleCheckResult(
        passed=passed,
        score=1.0 if passed else 0.0,
        reason="numeric match" if passed else "numeric mismatch",
        details={"actual": actual_f, "expected": expected_f},
    )


def check_schema(
    payload: Mapping[str, Any],
    required_fields: Mapping[str, type[Any] | tuple[type[Any], ...]],
) -> RuleCheckResult:
    """Verify that payload contains required keys with expected runtime types."""
    missing = sorted(k for k in required_fields if k not in payload)
    wrong_type = sorted(
        k
        for k, expected_type in required_fields.items()
        if k in payload and not isinstance(payload[k], expected_type)
    )
    total = len(required_fields)
    if total == 0:
        return RuleCheckResult(passed=True, score=1.0, reason="empty schema")
    valid = total - len(missing) - len(wrong_type)
    passed = not missing and not wrong_type
    return RuleCheckResult(
        passed=passed,
        score=max(0.0, valid / total),
        reason="schema valid" if passed else "schema validation failed",
        details={"missing": missing, "wrong_type": wrong_type},
    )


@dataclass(frozen=True, slots=True)
class _WeightedCheck:
    name: str
    weight: float
    fn: Callable[[], RuleCheckResult]


class RuleRewardEngine:
    """Combines weighted deterministic rule checks into one reproducible score."""

    def __init__(self) -> None:
        self._checks: list[_WeightedCheck] = []

    def add_check(
        self,
        name: str,
        fn: Callable[[], RuleCheckResult],
        *,
        weight: float = 1.0,
    ) -> None:
        """Register a named deterministic check with positive weight."""
        if weight <= 0.0:
            raise ValueError(f"Weight must be positive, got {weight}")
        self._checks.append(_WeightedCheck(name=name, weight=weight, fn=fn))

    def evaluate(self) -> RuleCheckResult:
        """Run all checks in registration order and return weighted result."""
        if not self._checks:
            return RuleCheckResult(
                passed=True, score=1.0, reason="no checks registered"
            )
        total_weight = sum(c.weight for c in self._checks)
        weighted_sum = 0.0
        all_passed = True
        per_check: dict[str, dict[str, Any]] = {}
        for check in self._checks:
            res = check.fn()
            all_passed = all_passed and res.passed
            weighted_sum += res.score * check.weight
            per_check[check.name] = {
                "passed": res.passed,
                "score": res.score,
                "reason": res.reason,
            }
        final_score = round(weighted_sum / total_weight, 6)
        return RuleCheckResult(
            passed=all_passed,
            score=final_score,
            reason="all checks passed" if all_passed else "one or more checks failed",
            details={"checks": per_check},
        )


def evaluate_all(checks: Sequence[RuleCheckResult]) -> RuleCheckResult:
    """Aggregate pre-computed RuleCheckResults with equal weights."""
    if not checks:
        return RuleCheckResult(passed=True, score=1.0, reason="no checks")
    score = round(sum(c.score for c in checks) / len(checks), 6)
    passed = all(c.passed for c in checks)
    return RuleCheckResult(
        passed=passed,
        score=score,
        reason="all passed" if passed else "partial failure",
    )
