"""Contracts for E39 cost planning: pre-run forecasts, budget decisions, tips.

Callers: packages/billing/costplan/*, DB cost_estimate_repo, API router, Web UI.
Constraints: Uses Decimal Money (never float/bool); decoupled from deferred E9.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from packages.contracts.common import Money, UtcDateTime, new_ulid, utc_now


class BudgetChoice(StrEnum):
    """Explicit user action when estimated or actual cost approaches budget cap."""

    proceed = "proceed"
    increase_budget = "increase_budget"
    reduce_scope = "reduce_scope"
    use_cheaper_model = "use_cheaper_model"
    stop = "stop"


class CostDriver(BaseModel):
    """Component driving forecasted or actual task cost (e.g. LLM, browser)."""

    model_config = ConfigDict(frozen=True)

    category: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=256)
    estimated_usd: Money = Decimal("0")
    share_pct: Decimal = Field(default=Decimal("0"), ge=Decimal("0"), le=Decimal("100"))


class SavingsTip(BaseModel):
    """Actionable cost-saving suggestion explicitly disclosing quality trade-offs."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=256)
    estimated_savings_usd: Money = Decimal("0")
    tradeoff: str = Field(min_length=1, max_length=512)
    preserves_safety_and_verify: bool = True


class CostEstimate(BaseModel):
    """Pre-run min/likely/max cost forecast range with confidence and drivers."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=new_ulid, min_length=1, max_length=128)
    task_id: str | None = Field(default=None, max_length=128)
    min_usd: Money
    likely_usd: Money
    max_usd: Money
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    drivers: list[CostDriver] = Field(default_factory=list)
    tips: list[SavingsTip] = Field(default_factory=list)
    actual_usd: Money | None = None
    created_at: UtcDateTime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def _validate_range_order(self) -> CostEstimate:
        if not (self.min_usd <= self.likely_usd <= self.max_usd):
            raise ValueError("Cost range must satisfy min_usd <= likely_usd <= max_usd")
        return self


class BudgetDecision(BaseModel):
    """User or policy response to a pre-run quote or mid-run budget overrun."""

    model_config = ConfigDict(frozen=True)

    choice: BudgetChoice
    new_budget_usd: Money | None = None
    approved_by: str = Field(min_length=1, max_length=128)
    reason: str = Field(default="", max_length=512)
    decided_at: UtcDateTime = Field(default_factory=utc_now)


__all__ = [
    "BudgetChoice",
    "BudgetDecision",
    "CostDriver",
    "CostEstimate",
    "SavingsTip",
]
