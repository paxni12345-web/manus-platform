"""Team/project monthly budget tracking, soft warnings, and hard-block policy.

Callers: task submission gate, enterprise spend_limits integration.
Constraints: Strictly Decimal math; blocks new tasks when exceeded & policy enabled.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

_PCT_QUANTUM: Final[Decimal] = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class TeamBudgetPolicy:
    """Budget cap and enforcement rules for a team or project."""

    team_id: str
    monthly_cap_usd: Decimal
    warn_at_pct: Decimal = Decimal("80")
    block_on_exceed: bool = True


@dataclass(frozen=True, slots=True)
class TeamBudgetStatus:
    """Current utilization, warning state, and whether new tasks are blocked."""

    team_id: str
    spent_usd: Decimal
    projected_usd: Decimal
    cap_usd: Decimal
    utilization_pct: Decimal
    warning_triggered: bool
    blocked: bool
    reason: str


def evaluate_team_budget(
    policy: TeamBudgetPolicy,
    *,
    spent_usd: Decimal,
    pending_usd: Decimal = Decimal("0"),
) -> TeamBudgetStatus:
    """Evaluate whether a team can start a new task under its budget policy."""
    projected = spent_usd + pending_usd
    if policy.monthly_cap_usd <= Decimal("0"):
        return TeamBudgetStatus(
            team_id=policy.team_id,
            spent_usd=spent_usd,
            projected_usd=projected,
            cap_usd=policy.monthly_cap_usd,
            utilization_pct=Decimal("100.00"),
            warning_triggered=True,
            blocked=policy.block_on_exceed,
            reason="team_budget_cap_zero",
        )

    utilization = ((projected / policy.monthly_cap_usd) * Decimal("100")).quantize(
        _PCT_QUANTUM, rounding=ROUND_HALF_UP
    )
    exceeded = projected > policy.monthly_cap_usd
    warning = utilization >= policy.warn_at_pct
    blocked = exceeded and policy.block_on_exceed
    reason = (
        "team_budget_exceeded"
        if blocked
        else ("team_budget_warning" if warning else "ok")
    )
    return TeamBudgetStatus(
        team_id=policy.team_id,
        spent_usd=spent_usd,
        projected_usd=projected,
        cap_usd=policy.monthly_cap_usd,
        utilization_pct=utilization,
        warning_triggered=warning,
        blocked=blocked,
        reason=reason,
    )


__all__ = ["TeamBudgetPolicy", "TeamBudgetStatus", "evaluate_team_budget"]
