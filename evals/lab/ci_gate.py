"""Confidence-interval aware CI/rollout gate for eval score deltas.

Callers: CI pipelines, scripts/run_eval_matrix.py, unit tests.
Constraints: Marks borderline deltas overlapping CI as 'need_more_runs'.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from statistics import NormalDist
from typing import Literal

from pydantic import BaseModel

GateDecision = Literal["pass", "fail", "need_more_runs"]

_NORM = NormalDist()


class CIGateResult(BaseModel):
    """Outcome of comparing candidate vs baseline with confidence bounds."""

    decision: GateDecision
    baseline_score: float
    candidate_score: float
    delta: float
    ci_low: float
    ci_high: float
    reason: str


def evaluate_ci_gate(
    *,
    baseline_score: float,
    candidate_score: float,
    ci_half_width: float,
    max_regression: float = 0.02,
) -> CIGateResult:
    """Decide pass / fail / need_more_runs from score delta and CI half-width."""
    if ci_half_width < 0.0:
        raise ValueError("ci_half_width must be >= 0")
    delta = round(candidate_score - baseline_score, 6)
    ci_low = round(delta - ci_half_width, 6)
    ci_high = round(delta + ci_half_width, 6)
    floor = -abs(max_regression)

    if ci_low >= floor:
        return CIGateResult(
            decision="pass",
            baseline_score=baseline_score,
            candidate_score=candidate_score,
            delta=delta,
            ci_low=ci_low,
            ci_high=ci_high,
            reason="Lower confidence bound is above regression threshold",
        )
    if ci_high < floor:
        return CIGateResult(
            decision="fail",
            baseline_score=baseline_score,
            candidate_score=candidate_score,
            delta=delta,
            ci_low=ci_low,
            ci_high=ci_high,
            reason="Entire confidence interval is below regression threshold",
        )
    return CIGateResult(
        decision="need_more_runs",
        baseline_score=baseline_score,
        candidate_score=candidate_score,
        delta=delta,
        ci_low=ci_low,
        ci_high=ci_high,
        reason="Confidence interval straddles regression threshold; run more samples",
    )


def evaluate_ci_gate_from_samples(
    *,
    baseline_samples: Sequence[float],
    candidate_samples: Sequence[float],
    confidence: float = 0.95,
    max_regression: float = 0.02,
) -> CIGateResult:
    """Compute normal-approx CI from sample lists and evaluate the CI gate."""
    if not baseline_samples or not candidate_samples:
        raise ValueError("Sample sequences must be non-empty")
    b_mean = sum(baseline_samples) / len(baseline_samples)
    c_mean = sum(candidate_samples) / len(candidate_samples)
    b_var = sum((x - b_mean) ** 2 for x in baseline_samples) / max(
        1, len(baseline_samples) - 1
    )
    c_var = sum((x - c_mean) ** 2 for x in candidate_samples) / max(
        1, len(candidate_samples) - 1
    )
    se = math.sqrt(b_var / len(baseline_samples) + c_var / len(candidate_samples))
    z = _NORM.inv_cdf(1.0 - (1.0 - confidence) / 2.0)
    return evaluate_ci_gate(
        baseline_score=b_mean,
        candidate_score=c_mean,
        ci_half_width=z * se,
        max_regression=max_regression,
    )


__all__ = [
    "CIGateResult",
    "GateDecision",
    "evaluate_ci_gate",
    "evaluate_ci_gate_from_samples",
]
