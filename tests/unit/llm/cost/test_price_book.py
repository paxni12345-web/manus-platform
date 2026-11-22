"""Unit tests for PriceBook effective-date pricing."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from packages.contracts.llm import Usage
from packages.llm.cost.price_book import PriceBook


def test_price_book_calculates_by_effective_date() -> None:
    book = PriceBook.from_mapping(
        {
            "prices": [
                {
                    "model_id": "claude-sonnet-4-6",
                    "version": "v1",
                    "effective_from": "2026-01-01",
                    "price_in_per_mtok": "3.00",
                    "price_out_per_mtok": "15.00",
                },
                {
                    "model_id": "claude-sonnet-4-6",
                    "version": "v2",
                    "effective_from": "2026-06-01",
                    "price_in_per_mtok": "2.00",
                    "price_out_per_mtok": "10.00",
                },
            ]
        }
    )
    usage = Usage(tokens_in=500_000, tokens_out=100_000)

    c_may = book.calculate_cost("claude-sonnet-4-6", usage, as_of=date(2026, 5, 15))
    assert c_may == Decimal("3.000000")

    c_july = book.calculate_cost("claude-sonnet-4-6", usage, as_of=date(2026, 7, 1))
    assert c_july == Decimal("2.000000")
