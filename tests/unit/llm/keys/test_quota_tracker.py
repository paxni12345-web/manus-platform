"""Unit tests for QuotaTracker."""

from __future__ import annotations

from decimal import Decimal

from packages.llm.keys.quota_tracker import (
    KeyQuotaLimit,
    QuotaAlertLevel,
    QuotaTracker,
)


def test_quota_tracker_warns_near_limit_and_marks_exhausted() -> None:
    tracker = QuotaTracker()
    tracker.set_limit(
        "k1",
        KeyQuotaLimit(
            max_spend_usd=Decimal("10.00"),
            max_requests=100,
            warn_ratio=Decimal("0.80"),
        ),
    )

    s1 = tracker.record("k1", spend_usd=Decimal("5.00"), requests=10)
    assert s1.alert_level == QuotaAlertLevel.ok
    assert s1.warning is None

    s2 = tracker.record("k1", spend_usd=Decimal("3.00"), requests=10)
    assert s2.alert_level == QuotaAlertLevel.warning
    assert s2.warning is not None

    s3 = tracker.record("k1", spend_usd=Decimal("2.00"), requests=1)
    assert s3.alert_level == QuotaAlertLevel.exhausted
    assert s3.spend_usd == Decimal("10.00")
