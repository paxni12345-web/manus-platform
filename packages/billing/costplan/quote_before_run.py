"""Pre-run quote gate requiring user confirmation before expensive tasks start.

Callers: task submission / API cost_estimates flow.
Constraints: Expensive runs never start without explicit decision or exempt policy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from packages.config.limits import DEFAULT_TASK_BUDGET_USD
from packages.contracts.costplan import (
    BudgetChoice,
    BudgetDecision,
    CostEstimate,
    SavingsTip,
)


@dataclass(frozen=True, slots=True)
class QuotePolicy:
    """Configurable threshold and exemption policy for pre-run quotes."""

    expensive_threshold_usd: Decimal = DEFAULT_TASK_BUDGET_USD
    exempt_user_ids: frozenset[str] = field(default_factory=frozenset)
    auto_approve_below_usd: Decimal | None = None


@dataclass(frozen=True, slots=True)
class QuoteCheckResult:
    """Outcome of evaluating whether a task requires a pre-run quote approval."""

    requires_approval: bool
    can_start: bool
    estimate: CostEstimate
    suggested_tips: list[SavingsTip]
    reason: str


class QuoteGate:
    """Blocks expensive task execution until user responds or policy exempts."""

    def evaluate(
        self,
        estimate: CostEstimate,
        *,
        user_id: str,
        policy: QuotePolicy | None = None,
        decision: BudgetDecision | None = None,
    ) -> QuoteCheckResult:
        """Evaluate whether execution may start immediately or must await quote."""
        active_policy = policy or QuotePolicy()
        threshold = active_policy.expensive_threshold_usd
        if active_policy.auto_approve_below_usd is not None:
            threshold = min(threshold, active_policy.auto_approve_below_usd)

        if user_id in active_policy.exempt_user_ids:
            return QuoteCheckResult(
                requires_approval=False,
                can_start=True,
                estimate=estimate,
                suggested_tips=list(estimate.tips),
                reason="exempt_policy",
            )

        if estimate.likely_usd <= threshold:
            return QuoteCheckResult(
                requires_approval=False,
                can_start=True,
                estimate=estimate,
                suggested_tips=list(estimate.tips),
                reason="within_threshold",
            )

        if decision is None:
            return QuoteCheckResult(
                requires_approval=True,
                can_start=False,
                estimate=estimate,
                suggested_tips=list(estimate.tips),
                reason="expensive_run_requires_user_confirmation",
            )

        if decision.choice == BudgetChoice.stop:
            return QuoteCheckResult(
                requires_approval=True,
                can_start=False,
                estimate=estimate,
                suggested_tips=list(estimate.tips),
                reason="user_declined_quote",
            )

        return QuoteCheckResult(
            requires_approval=True,
            can_start=True,
            estimate=estimate,
            suggested_tips=list(estimate.tips),
            reason=f"user_approved:{decision.choice.value}",
        )


__all__ = ["QuoteCheckResult", "QuoteGate", "QuotePolicy"]
