"""Unit tests for packages.skills.catalog.usage_stats."""

from __future__ import annotations

from packages.skills.catalog.usage_stats import SkillUsageEvent, SkillUsageTracker


def test_usage_tracker_aggregates_counts_rates_and_ratings() -> None:
    tracker = SkillUsageTracker()
    tracker.record(
        SkillUsageEvent("pdf-parse", success=True, latency_ms=100, rating=5.0)
    )
    tracker.record(
        SkillUsageEvent("pdf-parse", success=False, latency_ms=200, rating=3.0)
    )
    tracker.record(SkillUsageEvent("pdf-parse", success=True, latency_ms=300))

    summary = tracker.summarize("pdf-parse")
    assert summary.total_calls == 3
    assert summary.success_count == 2
    assert summary.failure_count == 1
    assert abs(summary.success_rate - (2 / 3)) < 1e-6
    assert summary.avg_latency_ms == 200.0
    assert summary.avg_rating == 4.0
