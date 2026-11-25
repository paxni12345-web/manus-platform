"""Stripe integration package (pure async httpx client + HMAC webhooks)."""

from __future__ import annotations

from packages.billing.stripe.checkout import (
    CheckoutSessionResult,
    create_checkout_session,
)
from packages.billing.stripe.client import StripeClient, StripeError
from packages.billing.stripe.portal import PortalSessionResult, create_portal_session
from packages.billing.stripe.sync import (
    ReconcileDiscrepancy,
    ReconcileReport,
    StripeSyncService,
)
from packages.billing.stripe.webhooks import (
    StripeWebhookHandler,
    WebhookResult,
    verify_stripe_signature,
)

__all__ = [
    "CheckoutSessionResult",
    "PortalSessionResult",
    "ReconcileDiscrepancy",
    "ReconcileReport",
    "StripeClient",
    "StripeError",
    "StripeSyncService",
    "StripeWebhookHandler",
    "WebhookResult",
    "create_checkout_session",
    "create_portal_session",
    "verify_stripe_signature",
]
