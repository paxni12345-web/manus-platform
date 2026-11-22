"""Unit tests for evals/lab/cost_quality_frontier.py Pareto dominance."""

from __future__ import annotations

from evals.lab.cost_quality_frontier import (
    FrontierInput,
    compute_cost_quality_frontier,
)


def test_dominated_points_are_marked() -> None:
    points = compute_cost_quality_frontier(
        [
            FrontierInput(
                label="cheap-good", model="m1", cost_usd=0.02, quality_score=0.80
            ),
            FrontierInput(
                label="expensive-worse", model="m2", cost_usd=0.05, quality_score=0.75
            ),
            FrontierInput(
                label="pricy-best", model="m3", cost_usd=0.08, quality_score=0.95
            ),
        ]
    )
    by_label = {p.label: p for p in points}
    assert by_label["cheap-good"].dominated is False
    assert by_label["pricy-best"].dominated is False
    assert by_label["expensive-worse"].dominated is True
    assert by_label["expensive-worse"].dominated_by == "cheap-good"
