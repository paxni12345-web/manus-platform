"""Multi-currency pricing, invoice-locked FX conversion, and currency rounding.

Callers: QuoteService, InvoiceService, and checkout calculators.
Constraints: Strict Decimal arithmetic; currency-specific minor-unit rounding.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode

CURRENCY_DECIMALS: Final[dict[str, int]] = {
    "USD": 2,
    "THB": 2,
    "EUR": 2,
    "GBP": 2,
    "SGD": 2,
    "JPY": 0,
    "KRW": 0,
    "VND": 0,
}


@dataclass(frozen=True, slots=True)
class LockedExchangeRate:
    """Exchange rate locked to a specific invoice so totals never drift."""

    invoice_id: str
    base_currency: str
    quote_currency: str
    rate: Decimal
    locked_at: datetime

    def __post_init__(self) -> None:
        if self.rate <= Decimal("0"):
            raise AppError(ErrorCode.VALIDATION_ERROR, "FX rate must be positive")


def round_currency(amount: Decimal, currency: str) -> Decimal:
    """Round a Decimal monetary amount to the currency's minor-unit precision."""
    code = currency.upper()
    places = CURRENCY_DECIMALS.get(code)
    if places is None:
        raise AppError(ErrorCode.VALIDATION_ERROR, f"Unsupported currency: {currency}")
    quantum = Decimal("1") if places == 0 else Decimal(f"1e-{places}")
    return amount.quantize(quantum, rounding=ROUND_HALF_UP)


class MultiCurrencyPricer:
    """Resolves direct currency prices or converts using invoice-locked FX rates."""

    def __init__(self) -> None:
        self._locked_rates: dict[tuple[str, str, str], LockedExchangeRate] = {}

    def lock_rate(
        self,
        invoice_id: str,
        base_currency: str,
        quote_currency: str,
        rate: Decimal,
        *,
        locked_at: datetime | None = None,
    ) -> LockedExchangeRate:
        """Lock an FX rate for an invoice (idempotent if same pair already locked)."""
        base = base_currency.upper()
        quote = quote_currency.upper()
        key = (invoice_id, base, quote)
        if key in self._locked_rates:
            return self._locked_rates[key]
        entry = LockedExchangeRate(
            invoice_id=invoice_id,
            base_currency=base,
            quote_currency=quote,
            rate=rate,
            locked_at=locked_at or utc_now(),
        )
        self._locked_rates[key] = entry
        return entry

    def get_locked_rate(
        self, invoice_id: str, base_currency: str, quote_currency: str
    ) -> LockedExchangeRate | None:
        """Return locked FX rate for an invoice pair if present."""
        return self._locked_rates.get(
            (invoice_id, base_currency.upper(), quote_currency.upper())
        )

    def resolve_price(
        self,
        *,
        invoice_id: str,
        target_currency: str,
        direct_prices: Mapping[str, Decimal],
        base_currency: str = "USD",
    ) -> Decimal:
        """Use direct price in target_currency if listed, else convert via locked FX."""
        target = target_currency.upper()
        normalized = {k.upper(): v for k, v in direct_prices.items()}
        if target in normalized:
            return round_currency(normalized[target], target)

        base = base_currency.upper()
        if base not in normalized:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Neither {target} nor base {base} present in direct_prices",
            )
        locked = self.get_locked_rate(invoice_id, base, target)
        if locked is None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"No locked FX rate for {invoice_id} ({base}->{target})",
            )
        return round_currency(normalized[base] * locked.rate, target)

    def convert_line_items(
        self,
        *,
        invoice_id: str,
        base_currency: str,
        target_currency: str,
        amounts: Sequence[Decimal],
    ) -> tuple[list[Decimal], Decimal]:
        """Convert line items and return (rounded_items, exact_sum_of_rounded_items)."""
        base = base_currency.upper()
        target = target_currency.upper()
        if base == target:
            rounded = [round_currency(a, target) for a in amounts]
            return rounded, sum(rounded, Decimal("0"))

        locked = self.get_locked_rate(invoice_id, base, target)
        if locked is None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"No locked FX rate for {invoice_id} ({base}->{target})",
            )
        rounded = [round_currency(a * locked.rate, target) for a in amounts]
        total = round_currency(sum(rounded, Decimal("0")), target)
        return rounded, total


__all__ = [
    "CURRENCY_DECIMALS",
    "LockedExchangeRate",
    "MultiCurrencyPricer",
    "round_currency",
]
