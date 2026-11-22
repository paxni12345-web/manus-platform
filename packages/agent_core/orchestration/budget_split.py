"""Parent-to-child budget splitting with reserved parent aggregation share.

Callers: agent_core/orchestration/map_reduce.py, agent_core/subagent_manager.py.
Constraints: Sum of child budgets + parent reserve <= parent_budget_usd.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal


@dataclass(frozen=True, slots=True)
class BudgetAllocation:
    """Split of parent USD budget into parent reserve and per-child allocations."""

    parent_total_usd: Decimal
    parent_reserve_usd: Decimal
    child_budgets_usd: tuple[Decimal, ...]

    @property
    def total_allocated_usd(self) -> Decimal:
        """Return total allocated USD (reserve + all children)."""
        return self.parent_reserve_usd + sum(self.child_budgets_usd, Decimal(0))


def split_budget(
    parent_budget_usd: Decimal,
    num_children: int,
    *,
    reserve_ratio: Decimal = Decimal("0.15"),
) -> BudgetAllocation:
    """Reserve parent aggregation budget and divide the remainder among children."""
    if parent_budget_usd <= Decimal(0):
        raise ValueError("parent_budget_usd must be positive")
    if num_children <= 0:
        raise ValueError("num_children must be positive")
    if not (Decimal(0) <= reserve_ratio < Decimal(1)):
        raise ValueError("reserve_ratio must be in [0, 1)")

    quant = Decimal("0.0001")
    reserve = (parent_budget_usd * reserve_ratio).quantize(quant, rounding=ROUND_DOWN)
    distributable = parent_budget_usd - reserve
    per_child = (distributable / Decimal(num_children)).quantize(
        quant, rounding=ROUND_DOWN
    )
    children = tuple(per_child for _ in range(num_children))
    return BudgetAllocation(
        parent_total_usd=parent_budget_usd,
        parent_reserve_usd=reserve,
        child_budgets_usd=children,
    )
