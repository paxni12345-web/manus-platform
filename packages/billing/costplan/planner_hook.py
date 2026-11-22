"""Planner hook exposing remaining budget and per-option cost estimates.

Callers: agent planner before selecting execution strategy.
Constraints: Tight budgets steer planner toward cheaper affordable options.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class PlanOption:
    """Candidate execution strategy with estimated cost and expected quality."""

    option_id: str
    description: str
    estimated_usd: Decimal
    quality_score: float
    model_id: str | None = None


@dataclass(frozen=True, slots=True)
class PlannerBudgetContext:
    """Budget-aware options surfaced to the planner."""

    remaining_budget_usd: Decimal
    options: tuple[PlanOption, ...]
    affordable_options: tuple[PlanOption, ...]
    recommended_option: PlanOption | None


def build_planner_budget_context(
    remaining_budget_usd: Decimal,
    candidates: Sequence[PlanOption],
) -> PlannerBudgetContext:
    """Filter candidate plans by remaining budget and recommend best affordable one."""
    ordered = tuple(
        sorted(candidates, key=lambda o: (o.estimated_usd, -o.quality_score))
    )
    affordable = tuple(o for o in ordered if o.estimated_usd <= remaining_budget_usd)

    recommended: PlanOption | None = None
    if affordable:
        recommended = max(
            affordable,
            key=lambda o: (o.quality_score, -o.estimated_usd),
        )

    return PlannerBudgetContext(
        remaining_budget_usd=remaining_budget_usd,
        options=ordered,
        affordable_options=affordable,
        recommended_option=recommended,
    )


__all__ = ["PlanOption", "PlannerBudgetContext", "build_planner_budget_context"]
