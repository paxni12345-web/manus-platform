"""Unit tests for `packages.gui_agent.grounding.calibration`."""

from __future__ import annotations

from packages.gui_agent.grounding.base import Target
from packages.gui_agent.grounding.calibration import (
    CalibrationSample,
    GrounderCalibrator,
)


def test_calibration_improves_click_accuracy() -> None:
    calibrator = GrounderCalibrator()
    samples = [
        CalibrationSample(
            expected_x=100, expected_y=200, observed_x=90, observed_y=205
        ),
        CalibrationSample(
            expected_x=300, expected_y=400, observed_x=290, observed_y=405
        ),
    ]
    profile = calibrator.fit(samples)
    raw_target = Target(ref="t1", x=490, y=505, confidence=0.9)
    adjusted = calibrator.apply(raw_target, profile)
    assert (adjusted.x, adjusted.y) == (500, 500)
