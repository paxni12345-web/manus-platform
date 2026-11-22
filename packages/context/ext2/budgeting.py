"""Role-based token budgeting: prevents any single role from starving others."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_ROLE_SHARES: dict[str, float] = {
    "planner": 0.25,
    "executor": 0.45,
    "verifier": 0.15,
    "subagent": 0.15,
}


@dataclass(frozen=True, slots=True)
class RoleBudget:
    """Allocated token budget and hard ceiling for a single agent role."""

    role: str
    allocated_tokens: int
    max_cap_tokens: int
    used_tokens: int = 0

    @property
    def remaining_tokens(self) -> int:
        """Remaining tokens available for this role."""
        return max(0, self.allocated_tokens - self.used_tokens)


class BudgetAllocator:
    """Splits total token budget across planner, executor, verifier, and subagent."""

    def __init__(
        self,
        total_budget: int,
        *,
        role_shares: dict[str, float] | None = None,
        max_single_role_share: float = 0.60,
    ) -> None:
        if total_budget <= 0:
            raise ValueError("total_budget must be positive")
        if not 0.0 < max_single_role_share < 1.0:
            raise ValueError("max_single_role_share must be in (0, 1)")
        self.total_budget = total_budget
        self._max_share = max_single_role_share
        shares = dict(role_shares or DEFAULT_ROLE_SHARES)
        total_weight = sum(shares.values())
        if total_weight <= 0:
            raise ValueError("role_shares must sum to > 0")
        self._shares = {k: v / total_weight for k, v in shares.items()}

    def allocate(self) -> dict[str, RoleBudget]:
        """Compute bounded token allocations for every configured role."""
        cap_tokens = int(self.total_budget * self._max_share)
        budgets: dict[str, RoleBudget] = {}
        assigned = 0
        roles = list(self._shares.items())
        for idx, (role, share) in enumerate(roles):
            if idx == len(roles) - 1:
                raw = max(0, self.total_budget - assigned)
            else:
                raw = int(self.total_budget * share)
            bounded = min(raw, cap_tokens)
            assigned += bounded
            budgets[role] = RoleBudget(
                role=role,
                allocated_tokens=bounded,
                max_cap_tokens=cap_tokens,
            )
        return budgets
