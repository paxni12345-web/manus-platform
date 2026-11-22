"""Unit tests for evals/lab/sample_size_planner.py statistical formula."""

from __future__ import annotations

import math
from statistics import NormalDist

from evals.lab.sample_size_planner import plan_sample_size


def test_sample_size_matches_reference_two_proportion_formula() -> None:
    plan = plan_sample_size(
        baseline_rate=0.70,
        min_detectable_effect=0.10,
        alpha=0.05,
        power=0.80,
    )
    norm = NormalDist()
    p1, p2 = 0.70, 0.80
    p_bar = 0.75
    z_a = norm.inv_cdf(0.975)
    z_b = norm.inv_cdf(0.80)
    expected = math.ceil(
        (
            (
                z_a * math.sqrt(2.0 * p_bar * (1.0 - p_bar))
                + z_b * math.sqrt(p1 * (1.0 - p1) + p2 * (1.0 - p2))
            )
            / (p2 - p1)
        )
        ** 2
    )
    assert plan.sample_size_per_arm == expected
    assert plan.sample_size_per_arm > 100
