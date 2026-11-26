"""Marketplace listing pricing calculator (free, one-time, sub, usage) + tax."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from packages.contracts.marketplace import Listing, PricingModel

_CENT = Decimal("0.01")


@dataclass(frozen=True)
class PriceBreakdown:
    """Itemized price calculation with discount and tax."""

    subtotal: Decimal
    discount_amount: Decimal
    taxable_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    currency: str


def _q(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def calculate_price(
    listing: Listing,
    *,
    quantity: int = 1,
    discount_pct: Decimal = Decimal("0"),
    tax_rate: Decimal = Decimal("0"),
) -> PriceBreakdown:
    """Calculate subtotal, discount, tax, and total for any PricingModel."""
    if quantity < 1:
        raise ValueError("quantity must be >= 1")
    if discount_pct < Decimal("0") or discount_pct > Decimal("100"):
        raise ValueError("discount_pct must be between 0 and 100")
    if tax_rate < Decimal("0") or tax_rate > Decimal("1"):
        raise ValueError("tax_rate must be between 0 and 1")

    if listing.pricing_model == PricingModel.free:
        subtotal = Decimal("0.00")
    elif listing.pricing_model in (PricingModel.one_time, PricingModel.subscription):
        subtotal = _q(listing.price_amount)
    else:
        subtotal = _q(listing.price_amount * Decimal(quantity))

    discount_amount = _q(subtotal * discount_pct / Decimal("100"))
    taxable_amount = _q(subtotal - discount_amount)
    tax_amount = _q(taxable_amount * tax_rate)
    total_amount = _q(taxable_amount + tax_amount)

    return PriceBreakdown(
        subtotal=subtotal,
        discount_amount=discount_amount,
        taxable_amount=taxable_amount,
        tax_amount=tax_amount,
        total_amount=total_amount,
        currency=listing.currency,
    )
