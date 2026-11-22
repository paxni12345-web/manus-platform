"""Reserve sizing tuner that avoids over-locking while covering peak actuals.

Callers: task pre-flight reservation (decoupled from E9 credit tables).
Constraints: Reserve is never below max historical actual threshold or min_usd.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from packages.contracts.costplan import CostEstimate

_USD_QUANTUM: Final[Decimal] = Decimal("0.000001")


@dataclass(frozen=True, slots=True)
class ReserveDecision:
    """Computed reservation amount and floor/ceiling metadata."""

    reserved_usd: Decimal
    floor_usd: Decimal
    buffer_applied_usd: Decimal


def tune_reserve(
    estimate: CostEstimate,
    *,
    max_historical_actual_usd: Decimal = Decimal("0"),
    safety_margin_pct: Decimal = Decimal("0.15"),
    max_reserve_cap_usd: Decimal | None = None,
) -> ReserveDecision:
    """Compute right-sized reserve around likely_usd, floored by historical max."""
    target = (estimate.likely_usd * (Decimal("1") + safety_margin_pct)).quantize(
        _USD_QUANTUM, rounding=ROUND_HALF_UP
    )
    # Never lock more than max_usd unless historical floor requires it
    bounded = min(target, estimate.max_usd)
    floor = max(estimate.min_usd, max_historical_actual_usd).quantize(
        _USD_QUANTUM, rounding=ROUND_HALF_UP
    )
    reserved = max(bounded, floor)

    if max_reserve_cap_usd is not None and max_reserve_cap_usd >= floor:
        reserved = min(reserved, max_reserve_cap_usd)

    reserved = reserved.quantize(_USD_QUANTUM, rounding=ROUND_HALF_UP)
    buffer_applied = max(Decimal("0"), reserved - estimate.likely_usd).quantize(
        _USD_QUANTUM, rounding=ROUND_HALF_UP
    )
    return ReserveDecision(
        reserved_usd=reserved,
        floor_usd=floor,
        buffer_applied_usd=buffer_applied,
    )


__all__ = ["ReserveDecision", "tune_reserve"]
