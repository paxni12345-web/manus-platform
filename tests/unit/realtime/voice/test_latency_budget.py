"""Unit tests for LatencyBudgetTracker."""

from __future__ import annotations

from packages.realtime.voice.latency_budget import LatencyBudgetTracker


def test_latency_budget_p50_p95_and_warnings() -> None:
    tracker = LatencyBudgetTracker(
        budgets_ms={"stt": 200.0, "llm": 500.0, "tts": 200.0, "e2e": 900.0}
    )
    for val in [100.0, 120.0, 150.0, 180.0, 260.0]:
        tracker.record("stt", val)

    report = tracker.report()
    stt = report["stt"]
    assert stt.count == 5
    assert stt.p50_ms == 150.0
    assert stt.p95_ms == 260.0
    assert stt.budget_exceeded_count == 1
    assert len(tracker.warnings) == 1
