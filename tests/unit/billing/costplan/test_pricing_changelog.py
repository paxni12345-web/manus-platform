"""Unit tests for packages/billing/costplan/pricing_changelog.py."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from packages.billing.costplan.pricing_changelog import (
    PriceChangeEntry,
    PricingChangelog,
)


def test_pricing_changelog_applies_effective_dates_accurately() -> None:
    """Old price applies before effective_at; new price applies from effective_at."""
    changelog = PricingChangelog()
    t1 = datetime(2026, 11, 1, 0, 0, tzinfo=UTC)
    t2 = datetime(2026, 11, 15, 0, 0, tzinfo=UTC)
    changelog.record_change(
        PriceChangeEntry(
            model_id="claude-sonnet",
            effective_at=t1,
            price_in_per_mtok=Decimal("3.00"),
            price_out_per_mtok=Decimal("15.00"),
            reason="Initial November pricing",
        )
    )
    changelog.record_change(
        PriceChangeEntry(
            model_id="claude-sonnet",
            effective_at=t2,
            price_in_per_mtok=Decimal("2.50"),
            price_out_per_mtok=Decimal("12.00"),
            reason="Mid-month price drop",
        )
    )

    assert changelog.get_price_at(
        "claude-sonnet", datetime(2026, 11, 10, tzinfo=UTC)
    ) == (
        Decimal("3.00"),
        Decimal("15.00"),
    )
    assert changelog.get_price_at(
        "claude-sonnet", datetime(2026, 11, 15, tzinfo=UTC)
    ) == (
        Decimal("2.50"),
        Decimal("12.00"),
    )
