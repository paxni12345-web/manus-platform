"""Unit tests for packages/billing/costplan/planner_hook.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.planner_hook import (
    PlanOption,
    build_planner_budget_context,
)


def test_tight_budget_selects_cheaper_plan_option() -> None:
    """When remaining budget is tight, planner hook recommends the cheaper option."""
    candidates = [
        PlanOption(
            option_id="deep_opus",
            description="Full multi-pass with large model",
            estimated_usd=Decimal("1.20"),
            quality_score=0.95,
            model_id="claude-opus",
        ),
        PlanOption(
            option_id="balanced_haiku",
            description="Focused search + fast model",
            estimated_usd=Decimal("0.25"),
            quality_score=0.82,
            model_id="claude-haiku",
        ),
    ]

    tight_ctx = build_planner_budget_context(Decimal("0.40"), candidates)
    assert tight_ctx.recommended_option is not None
    assert tight_ctx.recommended_option.option_id == "balanced_haiku"
    assert len(tight_ctx.affordable_options) == 1

    ample_ctx = build_planner_budget_context(Decimal("2.00"), candidates)
    assert ample_ctx.recommended_option is not None
    assert ample_ctx.recommended_option.option_id == "deep_opus"
