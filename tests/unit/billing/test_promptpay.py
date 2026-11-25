"""Unit tests for `packages.billing.promptpay`."""

from __future__ import annotations

from decimal import Decimal

import pytest

from packages.billing.promptpay import (
    build_promptpay_checkout_params,
    is_promptpay_eligible,
    supported_payment_methods,
)
from packages.contracts.errors import AppError, ErrorCode


def test_promptpay_only_offered_for_thb() -> None:
    """PromptPay is enabled for THB and excluded/rejected for non-THB currencies."""
    assert is_promptpay_eligible("THB") is True
    assert is_promptpay_eligible("thb") is True
    assert is_promptpay_eligible("usd") is False

    assert supported_payment_methods("thb") == ["card", "promptpay"]
    assert supported_payment_methods("usd") == ["card"]

    params = build_promptpay_checkout_params(
        owner="u_th",
        amount_thb=Decimal("350.50"),
        currency="THB",
        success_url="https://app.test/ok",
        cancel_url="https://app.test/cancel",
        credits_to_grant=Decimal("1000"),
    )
    assert params["payment_method_types"] == ["promptpay"]
    assert params["currency"] == "thb"
    assert params["unit_amount"] == 35050
    assert params["metadata"]["owner"] == "u_th"

    with pytest.raises(AppError) as err:
        build_promptpay_checkout_params(
            owner="u_us",
            amount_thb=Decimal("10.00"),
            currency="usd",
            success_url="https://app.test/ok",
            cancel_url="https://app.test/cancel",
        )
    assert err.value.code == ErrorCode.VALIDATION_ERROR
