"""Pareto cost-vs-quality frontier table and dominated-point classifier.

Callers: evals/lab/report_html.py, scripts/run_eval_matrix.py, unit tests.
Constraints: Pure Pydantic + stdlib; deterministic sorting.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel


class FrontierInput(BaseModel):
    """One evaluated model/configuration candidate."""

    label: str
    model: str
    cost_usd: float
    quality_score: float


class FrontierPoint(BaseModel):
    """Candidate annotated with Pareto-frontier dominance status."""

    label: str
    model: str
    cost_usd: float
    quality_score: float
    dominated: bool
    dominated_by: str | None = None


def compute_cost_quality_frontier(
    candidates: Sequence[FrontierInput],
) -> list[FrontierPoint]:
    """Mark points dominated by another with <= cost and >= quality."""
    ordered = sorted(candidates, key=lambda c: (c.cost_usd, -c.quality_score, c.label))
    points: list[FrontierPoint] = []
    for cand in ordered:
        dom_by: str | None = None
        for other in ordered:
            if other is cand:
                continue
            no_worse = (
                other.cost_usd <= cand.cost_usd
                and other.quality_score >= cand.quality_score
            )
            strictly_better = (
                other.cost_usd < cand.cost_usd
                or other.quality_score > cand.quality_score
            )
            if no_worse and strictly_better:
                dom_by = other.label
                break
        points.append(
            FrontierPoint(
                label=cand.label,
                model=cand.model,
                cost_usd=cand.cost_usd,
                quality_score=cand.quality_score,
                dominated=dom_by is not None,
                dominated_by=dom_by,
            )
        )
    return points


__all__ = ["FrontierInput", "FrontierPoint", "compute_cost_quality_frontier"]
