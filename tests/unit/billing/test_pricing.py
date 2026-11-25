"""Unit tests for `packages.billing.pricing`."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.pricing import PriceBook, usd_to_credits
from packages.contracts.errors import AppError, ErrorCode


def test_price_book_real_examples_exact_decimal() -> None:
    """Verify LLM, sandbox, and tool credit calculations with 20% markup."""
    book = PriceBook()
    # claude-sonnet-4-6: 100k in ($0.30) + 10k out ($0.15) = $0.45 * 1.2 * 100 = 54.00
    llm = book.llm_credits("claude-sonnet-4-6", tokens_in=100_000, tokens_out=10_000)
    assert llm == Decimal("54.000000")

    # sandbox: 50s * $0.0002 = $0.01 * 1.2 * 100 = 1.20 credits
    sbx = book.sandbox_credits(Decimal("50"))
    assert sbx == Decimal("1.200000")

    # image_gen: 2 * $0.04 = $0.08 * 1.2 * 100 = 9.60 credits
    img = book.tool_credits("image_gen", units=2)
    assert img == Decimal("9.600000")

    # unknown tool defaults to 0
    assert book.tool_credits("read_file", units=5) == Decimal("0.000000")


def test_price_book_validation() -> None:
    """Negative inputs or unknown models raise VALIDATION_ERROR."""
    book = PriceBook()
    with pytest.raises(AppError) as err1:
        book.llm_credits("unknown-model", tokens_in=10)
    assert err1.value.code == ErrorCode.VALIDATION_ERROR

    with pytest.raises(AppError) as err2:
        usd_to_credits(Decimal("-1"))
    assert err2.value.code == ErrorCode.VALIDATION_ERROR
