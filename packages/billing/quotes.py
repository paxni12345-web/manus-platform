"""Enterprise multi-item quote builder and converter to Invoice.

Callers: Enterprise sales API and billing contract provisioning.
Constraints: Strict Decimal arithmetic; converted invoice totals match quote totals.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from packages.contracts.billing import Invoice, PaymentStatus
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.marketplace import Quote, QuoteLineItem, QuoteStatus

_QUANTUM = Decimal("0.01")


def compute_line_total(item: QuoteLineItem) -> Decimal:
    """Compute discounted line total for a QuoteLineItem."""
    gross = Decimal(item.qty) * item.unit_price
    discount_factor = Decimal("1") - (item.discount_pct / Decimal("100"))
    return (gross * discount_factor).quantize(_QUANTUM, rounding=ROUND_HALF_UP)


def compute_quote_totals(
    items: Sequence[QuoteLineItem],
    *,
    tax_rate: Decimal = Decimal("0.00"),
) -> tuple[Decimal, Decimal, Decimal]:
    """Return (subtotal, tax_amount, total_amount) for quote line items."""
    if not items:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Quote must have at least one item")
    if tax_rate < Decimal("0"):
        raise AppError(ErrorCode.VALIDATION_ERROR, "tax_rate must be non-negative")
    subtotal = sum((compute_line_total(i) for i in items), Decimal("0.00")).quantize(
        _QUANTUM, rounding=ROUND_HALF_UP
    )
    tax_amount = (subtotal * tax_rate).quantize(_QUANTUM, rounding=ROUND_HALF_UP)
    total_amount = (subtotal + tax_amount).quantize(_QUANTUM, rounding=ROUND_HALF_UP)
    return subtotal, tax_amount, total_amount


class QuoteService:
    """Creates, validates, accepts, and converts enterprise Quotes into Invoices."""

    def create_quote(
        self,
        *,
        org_id: str,
        items: Sequence[QuoteLineItem],
        currency: str = "usd",
        tax_rate: Decimal = Decimal("0.00"),
        valid_days: int = 30,
        now: datetime | None = None,
    ) -> Quote:
        """Build a new draft Quote with exact computed tax and total."""
        if valid_days <= 0:
            raise AppError(ErrorCode.VALIDATION_ERROR, "valid_days must be positive")
        ts = now or utc_now()
        _, tax_amount, total_amount = compute_quote_totals(items, tax_rate=tax_rate)
        return Quote(
            org_id=org_id,
            currency=currency.lower(),
            items=tuple(items),
            tax_amount=tax_amount,
            total_amount=total_amount,
            valid_until=ts + timedelta(days=valid_days),
            status=QuoteStatus.draft,
            created_at=ts,
        )

    def accept_quote(self, quote: Quote, *, now: datetime | None = None) -> Quote:
        """Mark a non-expired draft or sent quote as accepted."""
        ts = now or utc_now()
        if quote.valid_until <= ts:
            raise AppError(ErrorCode.INVALID_TRANSITION, "Quote has expired")
        if quote.status not in {QuoteStatus.draft, QuoteStatus.sent}:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                f"Cannot accept quote in status {quote.status.value}",
            )
        return quote.model_copy(update={"status": QuoteStatus.accepted})

    def convert_to_invoice(
        self,
        quote: Quote,
        *,
        period: str,
        stripe_id: str | None = None,
    ) -> tuple[Quote, Invoice]:
        """Convert an accepted Quote into a pending Invoice with matching totals."""
        if quote.status != QuoteStatus.accepted:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                "Quote must be accepted before conversion to invoice",
            )
        invoice = Invoice(
            owner=quote.org_id,
            stripe_id=stripe_id or f"qt_{new_ulid()}",
            amount=quote.total_amount,
            currency=quote.currency,
            status=PaymentStatus.pending,
            period=period,
        )
        converted_quote = quote.model_copy(update={"status": QuoteStatus.converted})
        return converted_quote, invoice


__all__ = ["QuoteService", "compute_line_total", "compute_quote_totals"]
