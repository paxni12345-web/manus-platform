"""Unit tests for marketplace pricing calculation with discounts and tax."""

from __future__ import annotations

from decimal import Decimal

from packages.contracts.marketplace import Listing, ListingType, PricingModel
from packages.marketplace.pricing import calculate_price


def test_usage_pricing_with_discount_and_vat() -> None:
    listing = Listing(
        listing_type=ListingType.connector,
        slug="ocr-usage",
        title="OCR Usage",
        owner_id="creator-1",
        version="1.0.0",
        pricing_model=PricingModel.usage,
        price_amount=Decimal("2.50"),
        currency="thb",
    )
    breakdown = calculate_price(
        listing,
        quantity=40,
        discount_pct=Decimal("10"),
        tax_rate=Decimal("0.07"),
    )
    assert breakdown.subtotal == Decimal("100.00")
    assert breakdown.discount_amount == Decimal("10.00")
    assert breakdown.taxable_amount == Decimal("90.00")
    assert breakdown.tax_amount == Decimal("6.30")
    assert breakdown.total_amount == Decimal("96.30")
    assert breakdown.currency == "thb"


def test_free_listing_always_zero() -> None:
    listing = Listing(
        listing_type=ListingType.template,
        slug="free-tpl",
        title="Free Template",
        owner_id="creator-1",
        version="1.0.0",
        pricing_model=PricingModel.free,
        price_amount=Decimal("0.00"),
    )
    breakdown = calculate_price(listing, quantity=5, tax_rate=Decimal("0.07"))
    assert breakdown.total_amount == Decimal("0.00")
