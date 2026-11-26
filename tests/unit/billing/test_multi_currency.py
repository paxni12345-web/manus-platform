"""Unit tests for multi-currency pricing, FX locking, and rounding."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.multi_currency import MultiCurrencyPricer, round_currency
from packages.contracts.errors import AppError


def test_currency_specific_rounding() -> None:
    assert round_currency(Decimal("10.125"), "USD") == Decimal("10.13")
    assert round_currency(Decimal("1500.6"), "JPY") == Decimal("1501")
    assert round_currency(Decimal("99.994"), "THB") == Decimal("99.99")


def test_direct_price_or_locked_fx_and_line_item_sum_consistency() -> None:
    pricer = MultiCurrencyPricer()
    pricer.lock_rate("inv-1", "USD", "THB", Decimal("35.50"))

    direct = pricer.resolve_price(
        invoice_id="inv-1",
        target_currency="THB",
        direct_prices={"USD": Decimal("10.00"), "THB": Decimal("349.00")},
    )
    assert direct == Decimal("349.00")

    converted = pricer.resolve_price(
        invoice_id="inv-1",
        target_currency="THB",
        direct_prices={"USD": Decimal("10.00")},
    )
    assert converted == Decimal("355.00")

    items, total = pricer.convert_line_items(
        invoice_id="inv-1",
        base_currency="USD",
        target_currency="THB",
        amounts=[Decimal("1.01"), Decimal("2.02")],
    )
    assert sum(items, Decimal("0")) == total


def test_missing_locked_rate_raises() -> None:
    pricer = MultiCurrencyPricer()
    with pytest.raises(AppError):
        pricer.resolve_price(
            invoice_id="inv-missing",
            target_currency="THB",
            direct_prices={"USD": Decimal("10.00")},
        )
