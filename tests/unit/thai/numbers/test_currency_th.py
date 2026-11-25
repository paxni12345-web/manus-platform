"""Unit tests for packages.thai.numbers.currency_th."""

from __future__ import annotations

from decimal import Decimal

from packages.thai.numbers.currency_th import format_thb, parse_thb, split_baht_satang


def test_currency_formatting_and_parsing() -> None:
    assert format_thb(1234.5, style="symbol") == "฿1,234.50"
    assert format_thb(1234.5, style="code") == "THB 1,234.50"
    assert format_thb(1234.5, style="thai") == "1,234.50 บาท"
    assert format_thb(1500000, style="short") == "฿1.50M"
    assert split_baht_satang("123.45") == (123, 45)
    assert parse_thb("฿1,234.50") == Decimal("1234.50")
