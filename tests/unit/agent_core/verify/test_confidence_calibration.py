"""Unit tests for confidence_calibration."""

from __future__ import annotations

from packages.agent_core.verify.confidence_calibration import (
    CalibrationSample,
    CalibrationTracker,
)


def test_calibration_tracker_ece_and_threshold() -> None:
    samples = [
        CalibrationSample(
            predicted_confidence=0.35, predicted_pass=True, human_approved=False
        ),
        CalibrationSample(
            predicted_confidence=0.45, predicted_pass=True, human_approved=False
        ),
        CalibrationSample(
            predicted_confidence=0.85, predicted_pass=True, human_approved=True
        ),
        CalibrationSample(
            predicted_confidence=0.92, predicted_pass=True, human_approved=True
        ),
    ]
    tracker = CalibrationTracker(samples)
    metrics = tracker.compute_metrics(num_bins=10)
    assert metrics.sample_count == 4
    assert metrics.ece > 0.0
    assert metrics.recommended_uncertain_threshold == 0.8
    assert tracker.should_mark_uncertain(0.6) is True
    assert tracker.should_mark_uncertain(0.9) is False


def test_calibration_tracker_empty() -> None:
    tracker = CalibrationTracker(default_threshold=0.75)
    metrics = tracker.compute_metrics()
    assert metrics.sample_count == 0
    assert metrics.ece == 0.0
    assert metrics.recommended_uncertain_threshold == 0.75
