"""Unit tests for enterprise quotes and invoice conversion."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from packages.billing.quotes import QuoteService
from packages.contracts.errors import AppError
from packages.contracts.marketplace import QuoteLineItem, QuoteStatus


def test_quote_accept_and_convert_preserves_exact_totals() -> None:
    svc = QuoteService()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    items = [
        QuoteLineItem(
            sku="ENT-SEATS",
            description="Enterprise Seats",
            qty=10,
            unit_price=Decimal("100.00"),
            discount_pct=Decimal("10"),
        ),
        QuoteLineItem(
            sku="SUPPORT",
            description="Priority Support",
            qty=1,
            unit_price=Decimal("200.00"),
        ),
    ]
    # 10 * 100 * 0.9 + 200 = 900 + 200 = 1100; 7% tax = 77.00; total = 1177.00
    quote = svc.create_quote(
        org_id="org-1",
        items=items,
        tax_rate=Decimal("0.07"),
        valid_days=30,
        now=now,
    )
    assert quote.tax_amount == Decimal("77.00")
    assert quote.total_amount == Decimal("1177.00")

    accepted = svc.accept_quote(quote, now=now + timedelta(days=1))
    converted, invoice = svc.convert_to_invoice(accepted, period="2026-06")
    assert converted.status == QuoteStatus.converted
    assert invoice.amount == quote.total_amount
    assert invoice.owner == "org-1"


def test_expired_quote_cannot_be_accepted() -> None:
    svc = QuoteService()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    quote = svc.create_quote(
        org_id="org-1",
        items=[
            QuoteLineItem(sku="A", description="A", qty=1, unit_price=Decimal("10"))
        ],
        valid_days=5,
        now=now,
    )
    with pytest.raises(AppError):
        svc.accept_quote(quote, now=now + timedelta(days=6))
