"""Unit tests for packages/billing/costplan/estimator_calibration.py."""

from __future__ import annotations

from decimal import Decimal

from packages.billing.costplan.estimator_calibration import (
    CalibrationSample,
    calibrate_multipliers,
)
from packages.billing.costplan.step_estimator import StepKind


def test_calibration_reduces_error_on_historical_backtest() -> None:
    """Calibrating multipliers reduces MAE on biased historical samples."""
    samples = [
        CalibrationSample(
            kind=StepKind.browser,
            estimated_usd=Decimal("0.010"),
            actual_usd=Decimal("0.015"),
        ),
        CalibrationSample(
            kind=StepKind.browser,
            estimated_usd=Decimal("0.020"),
            actual_usd=Decimal("0.030"),
        ),
        CalibrationSample(
            kind=StepKind.llm,
            estimated_usd=Decimal("0.040"),
            actual_usd=Decimal("0.020"),
        ),
    ]
    report = calibrate_multipliers(samples)
    assert report.mae_after_usd < report.mae_before_usd
    assert report.multipliers[StepKind.browser] == Decimal("1.500000")
    assert report.multipliers[StepKind.llm] == Decimal("0.500000")
