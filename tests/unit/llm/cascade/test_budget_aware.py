"""Unit tests for BudgetAwareSelector."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.llm import LLMMessage, LLMRequest, LLMRole, TextBlock
from packages.llm.cascade.budget_aware import BudgetAwareSelector, ModelTierOption


def _tiers() -> tuple[ModelTierOption, ModelTierOption]:
    cheap = ModelTierOption(
        model_id="haiku",
        price_in_per_mtok=Decimal("0.25"),
        price_out_per_mtok=Decimal("1.25"),
        tier_rank=0,
    )
    expensive = ModelTierOption(
        model_id="opus",
        price_in_per_mtok=Decimal("15.00"),
        price_out_per_mtok=Decimal("75.00"),
        tier_rank=2,
    )
    return cheap, expensive


def test_low_budget_downgrades_and_warns() -> None:
    cheap, expensive = _tiers()
    req = LLMRequest(
        model="opus",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="plan")])],
        max_tokens=1000,
    )
    selector = BudgetAwareSelector(low_budget_threshold_usd=Decimal("0.05"))
    adj = selector.select(
        req,
        expensive,
        [cheap, expensive],
        remaining_budget_usd=Decimal("0.02"),
    )
    assert adj.downgraded is True
    assert adj.selected.model_id == "haiku"
    assert adj.warning is not None
    assert "Downgraded" in adj.warning


def test_ample_budget_keeps_preferred() -> None:
    cheap, expensive = _tiers()
    req = LLMRequest(
        model="opus",
        messages=[LLMMessage(role=LLMRole.user, content=[TextBlock(text="plan")])],
        max_tokens=500,
    )
    selector = BudgetAwareSelector(low_budget_threshold_usd=Decimal("0.05"))
    adj = selector.select(
        req,
        expensive,
        [cheap, expensive],
        remaining_budget_usd=Decimal("5.00"),
    )
    assert adj.downgraded is False
    assert adj.selected.model_id == "opus"
    assert adj.warning is None
