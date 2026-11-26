"""Unit tests for tiered, volume, and bundle pricing calculators."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.tiers import (
    BundlePackage,
    TierBracket,
    calculate_bundle_price,
    calculate_tiered_price,
    calculate_volume_price,
)
from packages.contracts.errors import AppError


def test_tiered_graduated_matches_contract_slices() -> None:
    brackets = [
        TierBracket(up_to=Decimal("100"), unit_price=Decimal("1.00")),
        TierBracket(up_to=Decimal("500"), unit_price=Decimal("0.80")),
        TierBracket(up_to=None, unit_price=Decimal("0.50")),
    ]
    # 100 * 1.00 + 400 * 0.80 + 100 * 0.50 = 100 + 320 + 50 = 470.00
    assert calculate_tiered_price(Decimal("600"), brackets) == Decimal("470.00")
    assert calculate_tiered_price(Decimal("0"), brackets) == Decimal("0.00")


def test_volume_pricing_applies_single_bracket_rate() -> None:
    brackets = [
        TierBracket(up_to=Decimal("100"), unit_price=Decimal("1.00")),
        TierBracket(up_to=None, unit_price=Decimal("0.75")),
    ]
    assert calculate_volume_price(Decimal("200"), brackets) == Decimal("150.00")


def test_bundle_pricing_with_and_without_overage() -> None:
    bundle = BundlePackage(
        name="Starter Pack",
        included_units=Decimal("1000"),
        bundle_price=Decimal("50.00"),
        overage_unit_price=Decimal("0.08"),
    )
    assert calculate_bundle_price(Decimal("800"), bundle) == Decimal("50.00")
    assert calculate_bundle_price(Decimal("1250"), bundle) == Decimal("70.00")


def test_negative_quantity_rejected() -> None:
    brackets = [TierBracket(up_to=None, unit_price=Decimal("1.00"))]
    with pytest.raises(AppError):
        calculate_tiered_price(Decimal("-1"), brackets)
