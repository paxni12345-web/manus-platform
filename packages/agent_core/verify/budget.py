"""Risk-tiered verification budget allocation using exact Decimal arithmetic.

Callers: Blind verifier, repair loop, unit tests.
Constraints: Total allocated budget must never exceed the task cap.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Final

from pydantic import BaseModel, ConfigDict, Field

from packages.agent_core.verify.checker_registry import CheckerMeta
from packages.contracts.common import Money
from packages.contracts.verify import CheckerRisk

_DEFAULT_TIER_WEIGHTS: Final[dict[CheckerRisk, Decimal]] = {
    CheckerRisk.low: Decimal("0.20"),
    CheckerRisk.medium: Decimal("0.35"),
    CheckerRisk.high: Decimal("0.45"),
}


class BudgetAllocation(BaseModel):
    """Per-tier and per-checker budget allocation bounded by task_cap_usd."""

    model_config = ConfigDict(frozen=True)

    task_cap_usd: Money
    per_tier_usd: dict[CheckerRisk, Money] = Field(default_factory=dict)
    per_checker_usd: dict[str, Money] = Field(default_factory=dict)
    total_allocated_usd: Money = Decimal("0")


class VerificationBudgetPolicy:
    """Allocates risk-tiered verification budgets without exceeding task_cap_usd."""

    def __init__(
        self,
        tier_weights: dict[CheckerRisk, Decimal] | None = None,
    ) -> None:
        weights = tier_weights or dict(_DEFAULT_TIER_WEIGHTS)
        total_weight = sum(weights.values(), Decimal("0"))
        if total_weight <= Decimal("0"):
            raise ValueError("Total tier weight must be positive")
        self._weights = {
            risk: weights.get(risk, Decimal("0")) / total_weight for risk in CheckerRisk
        }

    def allocate(
        self,
        checkers: Sequence[CheckerMeta],
        task_cap_usd: Decimal,
    ) -> BudgetAllocation:
        """Allocate risk-tiered budgets across checkers within task_cap_usd."""
        if task_cap_usd < Decimal("0"):
            raise ValueError("task_cap_usd must be non-negative")

        quant = Decimal("0.000001")
        per_tier: dict[CheckerRisk, Decimal] = {
            risk: (task_cap_usd * self._weights[risk]).quantize(quant)
            for risk in CheckerRisk
        }

        per_checker: dict[str, Decimal] = {}
        remaining_cap = task_cap_usd

        for risk in (CheckerRisk.low, CheckerRisk.medium, CheckerRisk.high):
            tier_checkers = [c for c in checkers if c.risk == risk]
            if not tier_checkers:
                continue
            tier_budget = min(per_tier[risk], remaining_cap)
            per_item = (tier_budget / Decimal(len(tier_checkers))).quantize(quant)
            for meta in tier_checkers:
                alloc = min(per_item, remaining_cap)
                per_checker[meta.id] = alloc
                remaining_cap -= alloc

        total_allocated = sum(per_checker.values(), Decimal("0"))
        return BudgetAllocation(
            task_cap_usd=task_cap_usd,
            per_tier_usd=per_tier,
            per_checker_usd=per_checker,
            total_allocated_usd=total_allocated,
        )

    @staticmethod
    def can_afford(
        spent_usd: Decimal,
        next_cost_usd: Decimal,
        task_cap_usd: Decimal,
    ) -> bool:
        """Return True if spent_usd + next_cost_usd does not exceed task_cap_usd."""
        if next_cost_usd < Decimal("0") or task_cap_usd < Decimal("0"):
            return False
        return (spent_usd + next_cost_usd) <= task_cap_usd


__all__ = ["BudgetAllocation", "VerificationBudgetPolicy"]
