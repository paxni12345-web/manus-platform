"""Tiered, volume, and bundle pricing calculators for billing contracts.

Callers: QuoteService, InvoiceService, and enterprise plan evaluators.
Constraints: Strict Decimal arithmetic; never use float for money or quantities.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from packages.contracts.errors import AppError, ErrorCode

_MONEY_QUANTUM = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class TierBracket:
    """Single graduated or volume pricing bracket (inclusive lower, optional upper)."""

    up_to: Decimal | None
    unit_price: Decimal
    flat_fee: Decimal = Decimal("0.00")


@dataclass(frozen=True, slots=True)
class BundlePackage:
    """Fixed-price bundle with included units and overage unit rate."""

    name: str
    included_units: Decimal
    bundle_price: Decimal
    overage_unit_price: Decimal


def _quantize_money(value: Decimal, quantum: Decimal = _MONEY_QUANTUM) -> Decimal:
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def _validate_brackets(brackets: Sequence[TierBracket]) -> list[TierBracket]:
    if not brackets:
        raise AppError(ErrorCode.VALIDATION_ERROR, "At least one bracket is required")
    ordered = sorted(
        brackets,
        key=lambda b: (b.up_to is None, b.up_to if b.up_to is not None else Decimal(0)),
    )
    prev_up: Decimal | None = Decimal("0")
    for idx, b in enumerate(ordered):
        if b.unit_price < Decimal("0") or b.flat_fee < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Bracket prices must be non-negative"
            )
        if b.up_to is None:
            if idx != len(ordered) - 1:
                raise AppError(
                    ErrorCode.VALIDATION_ERROR,
                    "Unbounded bracket must be the final bracket",
                )
        else:
            if prev_up is not None and b.up_to <= prev_up:
                raise AppError(
                    ErrorCode.VALIDATION_ERROR,
                    "Bracket upper bounds must be strictly increasing",
                )
            prev_up = b.up_to
    return ordered


def calculate_tiered_price(
    quantity: Decimal,
    brackets: Sequence[TierBracket],
    *,
    quantum: Decimal = _MONEY_QUANTUM,
) -> Decimal:
    """Compute graduated tiered price where each bracket applies to its slice."""
    if quantity < Decimal("0"):
        raise AppError(ErrorCode.VALIDATION_ERROR, "Quantity must be non-negative")
    ordered = _validate_brackets(brackets)
    if quantity == Decimal("0"):
        return _quantize_money(Decimal("0"), quantum)

    total = Decimal("0")
    lower = Decimal("0")
    for bracket in ordered:
        if quantity <= lower:
            break
        upper = bracket.up_to if bracket.up_to is not None else quantity
        slice_qty = min(quantity, upper) - lower
        if slice_qty > Decimal("0"):
            total += bracket.flat_fee + slice_qty * bracket.unit_price
        lower = upper
    return _quantize_money(total, quantum)


def calculate_volume_price(
    quantity: Decimal,
    brackets: Sequence[TierBracket],
    *,
    quantum: Decimal = _MONEY_QUANTUM,
) -> Decimal:
    """Compute volume price where the matching bracket rate applies to all units."""
    if quantity < Decimal("0"):
        raise AppError(ErrorCode.VALIDATION_ERROR, "Quantity must be non-negative")
    ordered = _validate_brackets(brackets)
    if quantity == Decimal("0"):
        return _quantize_money(Decimal("0"), quantum)

    matched = ordered[-1]
    for bracket in ordered:
        if bracket.up_to is None or quantity <= bracket.up_to:
            matched = bracket
            break
    total = matched.flat_fee + quantity * matched.unit_price
    return _quantize_money(total, quantum)


def calculate_bundle_price(
    quantity: Decimal,
    bundle: BundlePackage,
    *,
    quantum: Decimal = _MONEY_QUANTUM,
) -> Decimal:
    """Compute bundle price plus any overage beyond included_units."""
    if quantity < Decimal("0"):
        raise AppError(ErrorCode.VALIDATION_ERROR, "Quantity must be non-negative")
    if (
        bundle.included_units < Decimal("0")
        or bundle.bundle_price < Decimal("0")
        or bundle.overage_unit_price < Decimal("0")
    ):
        raise AppError(ErrorCode.VALIDATION_ERROR, "Bundle values must be non-negative")
    overage = max(Decimal("0"), quantity - bundle.included_units)
    total = bundle.bundle_price + overage * bundle.overage_unit_price
    return _quantize_money(total, quantum)


__all__ = [
    "BundlePackage",
    "TierBracket",
    "calculate_bundle_price",
    "calculate_tiered_price",
    "calculate_volume_price",
]
