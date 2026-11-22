"""Budget-aware model selector using exact Decimal arithmetic.

Callers: packages/llm/cascade/cascade_router.py and unit tests.
Constraints: Strictly Decimal cost math (no floats); emits warning on downgrade.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from packages.contracts.llm import LLMRequest
from packages.llm.base import estimate_request_tokens

_ONE_MILLION: Final[Decimal] = Decimal("1000000")
_DEFAULT_LOW_BUDGET_USD: Final[Decimal] = Decimal("0.05")


@dataclass(frozen=True, slots=True)
class ModelTierOption:
    """Candidate model tier with Decimal per-million-token pricing."""

    model_id: str
    price_in_per_mtok: Decimal
    price_out_per_mtok: Decimal
    tier_rank: int = 0

    def estimate_cost(self, tokens_in: int, max_tokens_out: int) -> Decimal:
        """Compute worst-case Decimal USD cost for the given token counts."""
        in_cost = (Decimal(max(0, tokens_in)) * self.price_in_per_mtok) / _ONE_MILLION
        out_cost = (
            Decimal(max(0, max_tokens_out)) * self.price_out_per_mtok
        ) / _ONE_MILLION
        return in_cost + out_cost


@dataclass(frozen=True, slots=True)
class BudgetAdjustment:
    """Result of budget-aware model selection."""

    selected: ModelTierOption
    downgraded: bool
    warning: str | None
    estimated_cost_usd: Decimal


class BudgetAwareSelector:
    """Selects or downgrades a model tier to stay within remaining task budget."""

    def __init__(
        self,
        *,
        low_budget_threshold_usd: Decimal = _DEFAULT_LOW_BUDGET_USD,
    ) -> None:
        self._low_budget_threshold = low_budget_threshold_usd

    def select(
        self,
        request: LLMRequest,
        preferred: ModelTierOption,
        candidates: Sequence[ModelTierOption],
        *,
        remaining_budget_usd: Decimal | None,
    ) -> BudgetAdjustment:
        """Return preferred option or downgrade to cheapest viable option."""
        tokens_in = estimate_request_tokens(request)
        pref_cost = preferred.estimate_cost(tokens_in, request.max_tokens)

        if remaining_budget_usd is None:
            return BudgetAdjustment(
                selected=preferred,
                downgraded=False,
                warning=None,
                estimated_cost_usd=pref_cost,
            )

        pool = list(candidates) or [preferred]
        cheapest = min(
            pool,
            key=lambda m: (m.estimate_cost(tokens_in, request.max_tokens), m.tier_rank),
        )
        cheapest_cost = cheapest.estimate_cost(tokens_in, request.max_tokens)

        is_low = remaining_budget_usd <= self._low_budget_threshold
        exceeds = pref_cost > remaining_budget_usd
        if (is_low or exceeds) and cheapest.model_id != preferred.model_id:
            reason = (
                "estimated_cost_exceeds_budget"
                if exceeds
                else "remaining_budget_below_threshold"
            )
            return BudgetAdjustment(
                selected=cheapest,
                downgraded=True,
                warning=(
                    f"Downgraded model from {preferred.model_id} to "
                    f"{cheapest.model_id} ({reason})"
                ),
                estimated_cost_usd=cheapest_cost,
            )

        warning = (
            f"Low budget ({remaining_budget_usd} USD) for {preferred.model_id}"
            if is_low or exceeds
            else None
        )
        return BudgetAdjustment(
            selected=preferred,
            downgraded=False,
            warning=warning,
            estimated_cost_usd=pref_cost,
        )


__all__ = ["BudgetAdjustment", "BudgetAwareSelector", "ModelTierOption"]
