"""Periodic revenue recognition schedule generator for accounting teams.

Callers: Finance reporting exports and enterprise contract settlement.
Constraints: Strict Decimal arithmetic; sum of recognized entries equals total_amount.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from packages.contracts.errors import AppError, ErrorCode

_QUANTUM = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class RecognitionEntry:
    """Single accounting period revenue recognition entry."""

    period_index: int
    period_label: str
    recognized_amount: Decimal
    deferred_remaining: Decimal


@dataclass(frozen=True, slots=True)
class RevenueSchedule:
    """Complete revenue recognition schedule for a prepaid contract or invoice."""

    contract_id: str
    currency: str
    total_amount: Decimal
    entries: tuple[RecognitionEntry, ...]

    @property
    def total_recognized(self) -> Decimal:
        """Return sum of all scheduled recognition entries."""
        return sum((e.recognized_amount for e in self.entries), Decimal("0.00"))


def _add_months(start: date, months: int) -> date:
    month_idx = (start.month - 1) + months
    year = start.year + month_idx // 12
    month = (month_idx % 12) + 1
    return date(year, month, 1)


def build_revenue_schedule(
    *,
    contract_id: str,
    total_amount: Decimal,
    periods: int,
    start_date: date,
    currency: str = "USD",
) -> RevenueSchedule:
    """Spread total_amount across `periods` months, reconciling final rounding."""
    if total_amount < Decimal("0"):
        raise AppError(ErrorCode.VALIDATION_ERROR, "total_amount must be non-negative")
    if periods <= 0:
        raise AppError(ErrorCode.VALIDATION_ERROR, "periods must be positive")

    total = total_amount.quantize(_QUANTUM, rounding=ROUND_HALF_UP)
    base_slice = (total / Decimal(periods)).quantize(_QUANTUM, rounding=ROUND_HALF_UP)

    entries: list[RecognitionEntry] = []
    remaining = total
    for idx in range(periods):
        period_date = _add_months(start_date, idx)
        label = period_date.strftime("%Y-%m")
        amt = remaining if idx == periods - 1 else min(base_slice, remaining)
        remaining = (remaining - amt).quantize(_QUANTUM, rounding=ROUND_HALF_UP)
        entries.append(
            RecognitionEntry(
                period_index=idx + 1,
                period_label=label,
                recognized_amount=amt,
                deferred_remaining=remaining,
            )
        )

    return RevenueSchedule(
        contract_id=contract_id,
        currency=currency.upper(),
        total_amount=total,
        entries=tuple(entries),
    )


__all__ = ["RecognitionEntry", "RevenueSchedule", "build_revenue_schedule"]
