"""Unit tests for AnomalyDetector."""

from __future__ import annotations

from decimal import Decimal

from packages.llm.cost.anomaly import AnomalyConfig, AnomalyDetector, CostEvent


def test_anomaly_detector_catches_loop_oversized_prompt_and_cost_spike() -> None:
    detector = AnomalyDetector(
        AnomalyConfig(
            max_step_cost_usd=Decimal("0.25"),
            max_prompt_tokens=50_000,
            loop_repeat_threshold=3,
        )
    )

    r1 = detector.observe(CostEvent(1, 1000, Decimal("0.01"), "fp-loop"))
    r2 = detector.observe(CostEvent(2, 1000, Decimal("0.01"), "fp-loop"))
    assert r1.is_anomalous is False
    assert r2.is_anomalous is False

    r3 = detector.observe(CostEvent(3, 1000, Decimal("0.01"), "fp-loop"))
    assert r3.is_anomalous is True
    assert "repeated_loop_detected" in r3.reasons

    spike = detector.observe(CostEvent(4, 75_000, Decimal("0.40"), "fp-huge"))
    assert spike.is_anomalous is True
    assert set(spike.reasons) == {"step_cost_spike", "oversized_prompt"}
