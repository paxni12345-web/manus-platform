"""Unit tests for packages/billing/costplan/step_estimator.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.step_estimator import (
    HistoricalStepCost,
    StepEstimator,
    StepInput,
    StepKind,
)


def test_step_estimator_within_40_percent_of_sample_actuals() -> None:
    """Estimated step costs stay within +-40% of sample actuals across kinds."""
    estimator = StepEstimator()
    estimator.calibrate_from_history(
        [
            HistoricalStepCost(kind=StepKind.browser, actual_usd=Decimal("0.010")),
            HistoricalStepCost(kind=StepKind.browser, actual_usd=Decimal("0.012")),
            HistoricalStepCost(kind=StepKind.gui, actual_usd=Decimal("0.015")),
            HistoricalStepCost(kind=StepKind.media, actual_usd=Decimal("0.050")),
            HistoricalStepCost(kind=StepKind.voice, actual_usd=Decimal("0.030")),
        ]
    )

    samples: list[tuple[StepInput, Decimal]] = [
        (StepInput(kind=StepKind.llm, label="summarize", units=1), Decimal("0.016")),
        (StepInput(kind=StepKind.browser, label="search", units=2), Decimal("0.023")),
        (StepInput(kind=StepKind.gui, label="click", units=1), Decimal("0.014")),
        (StepInput(kind=StepKind.media, label="render", units=1), Decimal("0.048")),
        (StepInput(kind=StepKind.voice, label="tts", units=1), Decimal("0.032")),
    ]

    for step, actual in samples:
        est = estimator.estimate_step(step).estimated_usd
        rel_error = abs(est - actual) / actual
        assert rel_error <= Decimal("0.40"), f"{step.kind}: {est} vs {actual}"
