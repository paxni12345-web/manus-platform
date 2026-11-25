"""Stripe Customer Portal session builder.

Callers: Billing API router (`POST /v1/billing/portal`).
Constraints: Pure async httpx via StripeClient; requires non-empty customer_id.
"""

from __future__ import annotations

from dataclasses import dataclass

from packages.billing.stripe.client import StripeClient
from packages.contracts.errors import AppError, ErrorCode


@dataclass(frozen=True, slots=True)
class PortalSessionResult:
    """Normalized Stripe Customer Portal session response."""

    id: str
    url: str
    customer_id: str


async def create_portal_session(
    client: StripeClient,
    *,
    customer_id: str,
    return_url: str,
    idempotency_key: str | None = None,
) -> PortalSessionResult:
    """Create a Stripe Billing Portal session for self-service management."""
    if not customer_id.strip():
        raise AppError(ErrorCode.VALIDATION_ERROR, "customer_id is required")
    raw = await client.create_portal_session(
        {"customer": customer_id, "return_url": return_url},
        idempotency_key=idempotency_key,
    )
    return PortalSessionResult(
        id=str(raw["id"]),
        url=str(raw["url"]),
        customer_id=customer_id,
    )


__all__ = ["PortalSessionResult", "create_portal_session"]
