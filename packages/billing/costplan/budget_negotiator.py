"""Mid-run budget negotiation: pauses before exceeding cap and proposes options.

Callers: agent_core / Cost Guard loop.
Constraints: Never auto-raises budget; requires explicit BudgetDecision to proceed.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from packages.contracts.costplan import BudgetChoice, BudgetDecision


@dataclass(frozen=True, slots=True)
class NegotiationState:
    """Result of checking next-step projected spend against the active cap."""

    should_pause: bool
    current_spend_usd: Decimal
    projected_total_usd: Decimal
    effective_cap_usd: Decimal
    options: tuple[BudgetChoice, ...]
    message: str


class BudgetNegotiator:
    """Enforces budget caps and offers explicit recovery choices on overrun."""

    _OVER_CAP_OPTIONS: tuple[BudgetChoice, ...] = (
        BudgetChoice.increase_budget,
        BudgetChoice.reduce_scope,
        BudgetChoice.use_cheaper_model,
        BudgetChoice.stop,
    )

    def check_before_step(
        self,
        *,
        current_spend_usd: Decimal,
        next_step_estimate_usd: Decimal,
        cap_usd: Decimal,
        decision: BudgetDecision | None = None,
    ) -> NegotiationState:
        """Return whether execution must pause before running the next step."""
        projected = current_spend_usd + next_step_estimate_usd
        effective_cap = cap_usd

        if decision is not None:
            if decision.choice == BudgetChoice.stop:
                return NegotiationState(
                    should_pause=True,
                    current_spend_usd=current_spend_usd,
                    projected_total_usd=projected,
                    effective_cap_usd=effective_cap,
                    options=(BudgetChoice.stop,),
                    message="Execution stopped by user decision.",
                )
            if (
                decision.choice == BudgetChoice.increase_budget
                and decision.new_budget_usd is not None
                and decision.new_budget_usd > cap_usd
            ):
                effective_cap = decision.new_budget_usd

        if projected <= effective_cap:
            return NegotiationState(
                should_pause=False,
                current_spend_usd=current_spend_usd,
                projected_total_usd=projected,
                effective_cap_usd=effective_cap,
                options=(),
                message="Projected spend is within budget cap.",
            )

        if decision is not None and decision.choice in {
            BudgetChoice.reduce_scope,
            BudgetChoice.use_cheaper_model,
        }:
            return NegotiationState(
                should_pause=False,
                current_spend_usd=current_spend_usd,
                projected_total_usd=projected,
                effective_cap_usd=effective_cap,
                options=(decision.choice,),
                message=f"Approved mitigation: {decision.choice.value}.",
            )

        return NegotiationState(
            should_pause=True,
            current_spend_usd=current_spend_usd,
            projected_total_usd=projected,
            effective_cap_usd=effective_cap,
            options=self._OVER_CAP_OPTIONS,
            message=(
                f"Projected spend ${projected} exceeds cap ${effective_cap}; "
                "explicit approval required."
            ),
        )


__all__ = ["BudgetNegotiator", "NegotiationState"]
