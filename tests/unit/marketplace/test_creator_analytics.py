"""Unit tests for privacy-preserving creator analytics."""

from __future__ import annotations

from dataclasses import fields
from decimal import Decimal

from packages.marketplace.creator_analytics import (
    CreatorAnalytics,
    CreatorMetricsSummary,
)


def test_creator_analytics_contains_no_pii_fields() -> None:
    analytics = CreatorAnalytics()
    analytics.record_install("lst-1")
    analytics.record_install("lst-1")
    analytics.record_usage("lst-1", success=True)
    analytics.record_usage("lst-1", success=False)
    analytics.record_revenue("lst-1", Decimal("45.00"))

    summary = analytics.get_summary("lst-1")
    assert summary.install_count == 2
    assert summary.usage_count == 2
    assert summary.error_count == 1
    assert summary.revenue_total == Decimal("45.00")

    field_names = {f.name for f in fields(CreatorMetricsSummary)}
    assert field_names == {
        "listing_id",
        "install_count",
        "usage_count",
        "error_count",
        "revenue_total",
    }
