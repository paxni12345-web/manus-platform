"""PromptPay (THB) payment method helper for Stripe Checkout/PaymentIntents.

Callers: Stripe checkout builder and billing API router.
Constraints: PromptPay is offered ONLY when currency is THB; strict Decimal math.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from packages.contracts.errors import AppError, ErrorCode

PROMPTPAY_CURRENCY = "thb"


def is_promptpay_eligible(currency: str) -> bool:
    """Return True iff currency is Thai Baht (THB)."""
    return currency.strip().lower() == PROMPTPAY_CURRENCY


def supported_payment_methods(currency: str) -> list[str]:
    """Return Stripe payment_method_types for currency (PromptPay only for THB)."""
    if is_promptpay_eligible(currency):
        return ["card", "promptpay"]
    return ["card"]


def build_promptpay_checkout_params(
    *,
    owner: str,
    amount_thb: Decimal,
    currency: str = "thb",
    success_url: str,
    cancel_url: str,
    credits_to_grant: Decimal | None = None,
) -> dict[str, Any]:
    """Build Stripe Checkout Session payload for PromptPay THB top-up."""
    if not is_promptpay_eligible(currency):
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            f"PromptPay requires THB currency, got {currency!r}",
        )
    if amount_thb <= Decimal("0"):
        raise AppError(ErrorCode.VALIDATION_ERROR, "PromptPay amount_thb must be > 0")
    satang = int(
        (amount_thb * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    )
    metadata: dict[str, str] = {"owner": owner, "payment_method": "promptpay"}
    if credits_to_grant is not None:
        metadata["credits"] = str(credits_to_grant)
    return {
        "mode": "payment",
        "payment_method_types": ["promptpay"],
        "currency": PROMPTPAY_CURRENCY,
        "unit_amount": satang,
        "success_url": success_url,
        "cancel_url": cancel_url,
        "metadata": metadata,
    }


__all__ = [
    "PROMPTPAY_CURRENCY",
    "build_promptpay_checkout_params",
    "is_promptpay_eligible",
    "supported_payment_methods",
]
