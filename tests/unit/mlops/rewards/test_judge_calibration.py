"""Unit tests for judge calibration and bias reporting."""

from __future__ import annotations

import pytest

from packages.mlops.rewards.judge_calibration import (
    CalibrationSample,
    apply_bias_correction,
    calibrate_judge,
)


@pytest.mark.unit
def test_judge_calibration_reports_bias_and_group_bias() -> None:
    samples = [
        CalibrationSample("s1", human_score=0.5, judge_score=0.8, group="short"),
        CalibrationSample("s2", human_score=0.6, judge_score=0.9, group="short"),
        CalibrationSample("s3", human_score=0.8, judge_score=0.82, group="long"),
        CalibrationSample("s4", human_score=0.7, judge_score=0.72, group="long"),
    ]
    report = calibrate_judge(samples, bias_threshold=0.1)
    assert report.count == 4
    assert report.bias > 0.1
    assert report.is_biased is True
    assert report.group_bias["short"] == pytest.approx(0.3, abs=1e-6)
    assert report.group_bias["long"] == pytest.approx(0.02, abs=1e-6)
    corrected = apply_bias_correction(0.8, report)
    assert corrected < 0.8
