"""Unit tests for packages/billing/costplan/plan_forecast.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.plan_forecast import PlanForecastInput, forecast_plan
from packages.billing.costplan.step_estimator import StepEstimator, StepInput, StepKind


def test_plan_forecast_range_covers_at_least_80_percent_of_actuals() -> None:
    """Forecast min..max range covers >= 80% of realistic actual run costs."""
    estimator = StepEstimator()
    cases: list[tuple[PlanForecastInput, Decimal]] = [
        (
            PlanForecastInput(
                steps=[
                    StepInput(kind=StepKind.llm, label="a"),
                    StepInput(kind=StepKind.browser, label="b"),
                ],
                risk_factors=["retries"],
            ),
            Decimal("0.025"),
        ),
        (
            PlanForecastInput(
                steps=[
                    StepInput(kind=StepKind.media, label="img"),
                    StepInput(kind=StepKind.llm, label="gen"),
                ],
                risk_factors=["slow_web"],
            ),
            Decimal("0.060"),
        ),
        (
            PlanForecastInput(
                steps=[
                    StepInput(kind=StepKind.voice, label="audio"),
                    StepInput(kind=StepKind.gui, label="ui"),
                ],
            ),
            Decimal("0.035"),
        ),
        (
            PlanForecastInput(
                steps=[StepInput(kind=StepKind.llm, label="plan", units=3)],
                risk_factors=["large_context"],
            ),
            Decimal("0.052"),
        ),
        (
            PlanForecastInput(
                steps=[StepInput(kind=StepKind.browser, label="crawl", units=4)],
                risk_factors=["retries", "slow_web"],
            ),
            Decimal("0.048"),
        ),
    ]

    covered = 0
    for plan, actual in cases:
        est = forecast_plan(estimator, plan)
        assert est.min_usd <= est.likely_usd <= est.max_usd
        assert sum(d.share_pct for d in est.drivers) == Decimal("100.00")
        if est.min_usd <= actual <= est.max_usd:
            covered += 1

    assert covered / len(cases) >= 0.8
