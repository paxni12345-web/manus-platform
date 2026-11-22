"""Unit tests for packages/billing/costplan/cost_explainer.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.cost_explainer import explain_cost
from packages.contracts.costplan import CostDriver


def test_cost_explainer_percentages_sum_to_100() -> None:
    """Driver share_pct values always sum to exactly 100.00%, even on thirds."""
    drivers = [
        CostDriver(
            category="browser", label="Web search", estimated_usd=Decimal("0.10")
        ),
        CostDriver(category="media", label="Slides", estimated_usd=Decimal("0.10")),
        CostDriver(category="llm", label="Synthesis", estimated_usd=Decimal("0.10")),
    ]
    explanation = explain_cost(drivers)
    assert explanation.total_pct == Decimal("100.00")
    assert sum((d.share_pct for d in explanation.drivers), Decimal("0")) == Decimal(
        "100.00"
    )
    assert "Web search" in explanation.summary_text
