"""In-process fake Stripe API server for checkout, portal, invoices, and webhooks."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field


class FakeStripeState:
    """In-memory Stripe state supporting idempotency and webhook replay/reordering."""

    def __init__(self, webhook_secret: str = "whsec_test_secret") -> None:  # noqa: S107
        self.webhook_secret = webhook_secret
        self.checkout_sessions: dict[str, dict[str, Any]] = {}
        self.portal_sessions: dict[str, dict[str, Any]] = {}
        self.subscriptions: dict[str, dict[str, Any]] = {}
        self.invoices: dict[str, dict[str, Any]] = {}
        self.idempotency_cache: dict[str, dict[str, Any]] = {}
        self.webhook_deliveries: list[dict[str, Any]] = []
        self._seq = 0

    def next_id(self, prefix: str) -> str:
        self._seq += 1
        return f"{prefix}_{self._seq}"


class CheckoutSessionCreateIn(BaseModel):
    """Minimal Stripe checkout session creation payload."""

    mode: str = "subscription"
    customer: str | None = None
    success_url: str = "https://app.local/billing?success=1"
    cancel_url: str = "https://app.local/billing?canceled=1"
    line_items: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, str] = Field(default_factory=dict)


class PortalSessionCreateIn(BaseModel):
    """Minimal Stripe billing portal session creation payload."""

    customer: str
    return_url: str = "https://app.local/billing"


def sign_stripe_webhook(
    payload: bytes | str,
    secret: str = "whsec_test_secret",  # noqa: S107
    *,
    timestamp: int | None = None,
) -> str:
    """Generate a valid Stripe-Signature header (`t=...,v1=...`) for tests."""
    ts = int(time.time()) if timestamp is None else timestamp
    body = payload.encode("utf-8") if isinstance(payload, str) else payload
    signed = f"{ts}.".encode() + body
    sig = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return f"t={ts},v1={sig}"


def build_webhook_event(
    event_type: str,
    data_object: dict[str, Any],
    *,
    event_id: str | None = None,
    created: int | None = None,
) -> dict[str, Any]:
    """Construct a Stripe-compatible webhook event envelope."""
    ts = int(time.time()) if created is None else created
    eid = event_id or f"evt_{ts}_{abs(hash(event_type)) % 10000}"
    return {
        "id": eid,
        "object": "event",
        "api_version": "2024-06-20",
        "created": ts,
        "type": event_type,
        "data": {"object": data_object},
    }


def build_reordered_and_duplicate_events(
    *,
    owner: str,
    customer_id: str = "cus_test_1",
    invoice_id: str = "in_test_1",
    amount_paid_cents: int = 2000,
) -> list[dict[str, Any]]:
    """Return out-of-order + duplicate Stripe events for idempotency/chaos tests."""
    paid_evt = build_webhook_event(
        "invoice.paid",
        {
            "id": invoice_id,
            "customer": customer_id,
            "amount_paid": amount_paid_cents,
            "currency": "usd",
            "status": "paid",
            "metadata": {"owner": owner, "credits": "2000"},
        },
        event_id=f"evt_paid_{invoice_id}",
        created=2000,
    )
    created_evt = build_webhook_event(
        "invoice.created",
        {
            "id": invoice_id,
            "customer": customer_id,
            "amount_due": amount_paid_cents,
            "currency": "usd",
            "status": "open",
            "metadata": {"owner": owner},
        },
        event_id=f"evt_created_{invoice_id}",
        created=1000,
    )
    # Out-of-order (paid arrives before created) + duplicate delivery
    return [paid_evt, created_evt, paid_evt]


def create_fake_stripe_app(
    state: FakeStripeState | None = None,
) -> tuple[FastAPI, FakeStripeState]:
    """Build an in-process FastAPI fake Stripe server."""
    st = state or FakeStripeState()
    app = FastAPI(title="FakeStripe")

    @app.post("/v1/checkout/sessions")
    async def create_checkout_session(
        request: Request,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> dict[str, Any]:
        if idempotency_key and idempotency_key in st.idempotency_cache:
            return st.idempotency_cache[idempotency_key]

        raw = await request.body()
        data = json.loads(raw.decode("utf-8")) if raw else {}
        body = CheckoutSessionCreateIn.model_validate(data)
        sid = st.next_id("cs_test")
        session = {
            "id": sid,
            "object": "checkout.session",
            "mode": body.mode,
            "customer": body.customer or st.next_id("cus_test"),
            "url": f"https://checkout.stripe.test/c/pay/{sid}",
            "success_url": body.success_url,
            "cancel_url": body.cancel_url,
            "status": "open",
            "metadata": body.metadata,
        }
        st.checkout_sessions[sid] = session
        if idempotency_key:
            st.idempotency_cache[idempotency_key] = session
        return session

    @app.post("/v1/billing_portal/sessions")
    async def create_portal_session(
        body: PortalSessionCreateIn,
        idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ) -> dict[str, Any]:
        if idempotency_key and idempotency_key in st.idempotency_cache:
            return st.idempotency_cache[idempotency_key]

        pid = st.next_id("bps_test")
        session = {
            "id": pid,
            "object": "billing_portal.session",
            "customer": body.customer,
            "return_url": body.return_url,
            "url": f"https://billing.stripe.test/p/session/{pid}",
        }
        st.portal_sessions[pid] = session
        if idempotency_key:
            st.idempotency_cache[idempotency_key] = session
        return session

    @app.get("/v1/subscriptions/{sub_id}")
    def get_subscription(sub_id: str) -> dict[str, Any]:
        sub = st.subscriptions.get(sub_id)
        if sub is None:
            raise HTTPException(status_code=404, detail="Subscription not found")
        return sub

    @app.post("/v1/subscriptions/{sub_id}/cancel")
    def cancel_subscription(sub_id: str) -> dict[str, Any]:
        sub = st.subscriptions.get(sub_id)
        if sub is None:
            sub = {"id": sub_id, "object": "subscription", "status": "canceled"}
        else:
            sub["status"] = "canceled"
            sub["cancel_at_period_end"] = True
        st.subscriptions[sub_id] = sub
        return sub

    @app.get("/v1/invoices")
    def list_invoices(customer: str | None = None) -> dict[str, Any]:
        items = list(st.invoices.values())
        if customer:
            items = [inv for inv in items if inv.get("customer") == customer]
        return {"object": "list", "data": items}

    return app, st


__all__ = [
    "CheckoutSessionCreateIn",
    "FakeStripeState",
    "PortalSessionCreateIn",
    "build_reordered_and_duplicate_events",
    "build_webhook_event",
    "create_fake_stripe_app",
    "sign_stripe_webhook",
]
