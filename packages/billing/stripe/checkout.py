"""Stripe Checkout Session builder for plan subscriptions and credit top-ups.

Callers: Billing API router (`POST /v1/billing/checkout`, `POST /v1/credits/topup`).
Constraints: Always binds `metadata.owner`; supports PromptPay when currency == THB.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from packages.billing.promptpay import supported_payment_methods
from packages.billing.stripe.client import StripeClient
from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True, slots=True)
class CheckoutSessionResult:
    """Normalized Stripe Checkout Session response."""

    id: str
    url: str
    owner: str
    mode: str
    metadata: dict[str, str]


async def create_checkout_session(
    client: StripeClient,
    *,
    owner: str,
    mode: str,
    success_url: str,
    cancel_url: str,
    price_id: str | None = None,
    plan_id: str | None = None,
    credits_to_grant: Decimal | None = None,
    amount_minor: int | None = None,
    currency: str = "usd",
    customer_id: str | None = None,
    idempotency_key: str | None = None,
) -> CheckoutSessionResult:
    """Create a Stripe Checkout Session for a subscription or credit top-up."""
    if mode not in {"subscription", "payment"}:
        raise AppError(
            ErrorCode.VALIDATION_ERROR, f"Unsupported checkout mode: {mode!r}"
        )

    metadata: dict[str, str] = {"owner": owner}
    if plan_id is not None:
        metadata["plan_id"] = plan_id
    if credits_to_grant is not None:
        if credits_to_grant <= Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "credits_to_grant must be positive"
            )
        metadata["credits"] = str(credits_to_grant)

    payload: dict[str, Any] = {
        "mode": mode,
        "success_url": success_url,
        "cancel_url": cancel_url,
        "client_reference_id": owner,
        "metadata": metadata,
        "payment_method_types": (
            ["card"] if mode == "subscription" else supported_payment_methods(currency)
        ),
    }
    if customer_id:
        payload["customer"] = customer_id

    if price_id:
        payload["line_items"] = [{"price": price_id, "quantity": 1}]
    elif mode == "payment" and amount_minor is not None and amount_minor > 0:
        payload["line_items"] = [
            {
                "price_data": {
                    "currency": currency.lower(),
                    "unit_amount": amount_minor,
                    "product_data": {"name": "Credit Top-Up"},
                },
                "quantity": 1,
            }
        ]
    elif mode == "payment" and credits_to_grant is not None:
        # Default $0.01 per credit (100 credits = $1.00 = 100 cents)
        cents = int(credits_to_grant.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        payload["line_items"] = [
            {
                "price_data": {
                    "currency": currency.lower(),
                    "unit_amount": max(cents, 1),
                    "product_data": {"name": "Credit Top-Up"},
                },
                "quantity": 1,
            }
        ]
    else:
        raise AppError(
            ErrorCode.VALIDATION_ERROR,
            "Checkout requires price_id or positive payment amount/credits",
        )

    raw = await client.create_checkout_session(payload, idempotency_key=idempotency_key)
    return CheckoutSessionResult(
        id=str(raw["id"]),
        url=str(raw["url"]),
        owner=owner,
        mode=mode,
        metadata=metadata,
    )


__all__ = ["CheckoutSessionResult", "create_checkout_session"]
