"""Partner wholesale pricing with volume tiers and effective-date windows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

_CENT = Decimal("0.01")


def _q(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class VolumeTier:
    """Minimum seat/unit threshold and percentage discount."""

    min_units: int
    discount_pct: Decimal


@dataclass(frozen=True)
class WholesaleContract:
    """Time-bounded wholesale pricing schedule for a partner."""

    partner_id: str
    sku: str
    base_unit_price: Decimal
    effective_from: datetime
    effective_until: datetime | None
    tiers: tuple[VolumeTier, ...] = ()

    def is_effective(self, at: datetime) -> bool:
        """Return True if at falls within [effective_from, effective_until)."""
        if at < self.effective_from:
            return False
        if self.effective_until is not None and at >= self.effective_until:
            return False
        return True


def calculate_wholesale_total(
    contracts: list[WholesaleContract],
    *,
    partner_id: str,
    sku: str,
    units: int,
    at: datetime,
) -> Decimal:
    """Compute total wholesale price using the contract effective at `at`."""
    if units < 1:
        raise ValueError("units must be >= 1")
    active = [
        c
        for c in contracts
        if c.partner_id == partner_id and c.sku == sku and c.is_effective(at)
    ]
    if not active:
        raise LookupError(
            f"No effective wholesale contract for {partner_id}/{sku} at {at}"
        )
    contract = max(active, key=lambda c: c.effective_from)
    applicable_discount = Decimal("0")
    for tier in sorted(contract.tiers, key=lambda t: t.min_units):
        if units >= tier.min_units:
            applicable_discount = tier.discount_pct

    gross = contract.base_unit_price * Decimal(units)
    multiplier = (Decimal("100") - applicable_discount) / Decimal("100")
    return _q(gross * multiplier)
