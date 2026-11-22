"""Statistical sample-size planner for eval A/B comparisons.

Callers: scripts/run_eval_matrix.py, CI planning, unit tests.
Constraints: Pure Python + stdlib statistics.NormalDist; deterministic.
"""

from __future__ import annotations

import math
from statistics import NormalDist

from pydantic import BaseModel, Field

_NORM = NormalDist()


class SampleSizePlan(BaseModel):
    """Calculated minimum sample size per arm to detect a minimum effect."""

    baseline_rate: float
    min_detectable_effect: float
    alpha: float
    power: float
    sample_size_per_arm: int = Field(ge=1)


def plan_sample_size(
    *,
    baseline_rate: float = 0.80,
    min_detectable_effect: float = 0.05,
    alpha: float = 0.05,
    power: float = 0.80,
) -> SampleSizePlan:
    """Compute per-arm sample size for a two-sided two-proportion z-test."""
    if not (0.0 < baseline_rate < 1.0):
        raise ValueError("baseline_rate must be strictly between 0 and 1")
    if min_detectable_effect <= 0.0:
        raise ValueError("min_detectable_effect must be > 0")
    if not (0.0 < alpha < 1.0) or not (0.0 < power < 1.0):
        raise ValueError("alpha and power must be strictly between 0 and 1")

    p1 = baseline_rate
    p2 = min(0.9999, max(0.0001, baseline_rate + min_detectable_effect))
    if abs(p2 - p1) < 1e-9:
        p2 = max(0.0001, baseline_rate - min_detectable_effect)
    p_bar = (p1 + p2) / 2.0

    z_alpha = _NORM.inv_cdf(1.0 - alpha / 2.0)
    z_beta = _NORM.inv_cdf(power)

    num = z_alpha * math.sqrt(2.0 * p_bar * (1.0 - p_bar)) + z_beta * math.sqrt(
        p1 * (1.0 - p1) + p2 * (1.0 - p2)
    )
    n = math.ceil((num / (p2 - p1)) ** 2)
    return SampleSizePlan(
        baseline_rate=baseline_rate,
        min_detectable_effect=min_detectable_effect,
        alpha=alpha,
        power=power,
        sample_size_per_arm=max(1, n),
    )


__all__ = ["SampleSizePlan", "plan_sample_size"]
