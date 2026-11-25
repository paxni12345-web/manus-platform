"""Stripe webhook signature verification, atomic event claim, and dispatch.

Callers: Billing webhook API endpoint and integration/chaos tests.
Constraints: Stdlib HMAC-SHA256 verification (t=...,v1=...); invalid sig -> 401.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from packages.billing.credits import CreditService
from packages.billing.dunning import DunningService
from packages.billing.invoices import InvoiceService
from packages.contracts.billing import PaymentStatus
from packages.contracts.errors import AppError, ErrorCode
from packages.db.repositories.stripe_event_repo import StripeEventRepository

SubscriptionCallback = Callable[[str, dict[str, Any]], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class WebhookResult:
    """Outcome of handling a Stripe webhook delivery."""

    event_id: str
    event_type: str
    status: str  # "processed" | "duplicate" | "ignored"


def verify_stripe_signature(
    payload: bytes,
    sig_header: str,
    secret: str,
    *,
    tolerance_seconds: int = 300,
    now: int | None = None,
) -> None:
    """Verify Stripe-Signature header (`t=...,v1=...`) using stdlib HMAC-SHA256."""
    if not sig_header or not secret:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Missing Stripe signature")

    timestamp: int | None = None
    signatures: list[str] = []
    for part in sig_header.split(","):
        key, _, val = part.strip().partition("=")
        if key == "t":
            try:
                timestamp = int(val)
            except ValueError as exc:
                raise AppError(
                    ErrorCode.AUTH_UNAUTHORIZED, "Invalid Stripe signature timestamp"
                ) from exc
        elif key == "v1" and val:
            signatures.append(val)

    if timestamp is None or not signatures:
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Malformed Stripe signature header")

    current_ts = int(time.time()) if now is None else now
    if abs(current_ts - timestamp) > tolerance_seconds:
        raise AppError(
            ErrorCode.AUTH_UNAUTHORIZED, "Stripe signature timestamp expired"
        )

    signed_payload = f"{timestamp}.".encode() + payload
    expected = hmac.new(
        secret.encode("utf-8"), signed_payload, hashlib.sha256
    ).hexdigest()
    if not any(hmac.compare_digest(expected, sig) for sig in signatures):
        raise AppError(ErrorCode.AUTH_UNAUTHORIZED, "Invalid Stripe webhook signature")


@dataclass
class StripeWebhookHandler:
    """Idempotent dispatcher for Stripe webhook events."""

    webhook_secret: str
    event_repo: StripeEventRepository
    credit_service: CreditService | None = None
    invoice_service: InvoiceService | None = None
    dunning_service: DunningService | None = None
    on_subscription_event: SubscriptionCallback | None = None
    _sub_timestamps: dict[str, int] = field(default_factory=dict)

    async def handle(
        self,
        payload: bytes,
        sig_header: str,
        *,
        now: int | None = None,
    ) -> WebhookResult:
        """Verify signature, claim event atomically, and dispatch handler."""
        verify_stripe_signature(payload, sig_header, self.webhook_secret, now=now)
        try:
            event = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Invalid webhook JSON") from exc

        event_id = str(event.get("id") or "")
        event_type = str(event.get("type") or "")
        if not event_id or not event_type:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Missing event id or type")

        claimed = await self.event_repo.claim(event_id, event_type)
        if not claimed:
            return WebhookResult(
                event_id=event_id, event_type=event_type, status="duplicate"
            )

        data_obj = event.get("data", {}).get("object", {})
        created_ts = int(event.get("created") or 0)
        status = await self._dispatch(event_id, event_type, data_obj, created_ts)
        await self.event_repo.mark_processed(event_id)
        return WebhookResult(event_id=event_id, event_type=event_type, status=status)

    async def _dispatch(
        self,
        event_id: str,
        event_type: str,
        obj: dict[str, Any],
        created_ts: int,
    ) -> str:
        if event_type == "checkout.session.completed":
            meta = obj.get("metadata") or {}
            owner = str(meta.get("owner") or obj.get("client_reference_id") or "")
            raw_credits = meta.get("credits")
            if owner and raw_credits and self.credit_service is not None:
                await self.credit_service.grant(
                    owner,
                    Decimal(str(raw_credits)),
                    ref=f"stripe:{event_id}",
                )
            return "processed"

        if event_type in {"invoice.paid", "invoice.payment_failed"}:
            owner = str(
                (obj.get("metadata") or {}).get("owner") or obj.get("customer") or ""
            )
            stripe_inv_id = str(obj.get("id") or event_id)
            amount_cents = int(obj.get("amount_paid") or obj.get("amount_due") or 0)
            amount = Decimal(amount_cents) / Decimal("100")
            currency = str(obj.get("currency") or "usd")
            period = str(obj.get("period_start") or "current")
            pdf_key = obj.get("invoice_pdf")
            pay_status = (
                PaymentStatus.paid
                if event_type == "invoice.paid"
                else PaymentStatus.failed
            )
            if owner and self.invoice_service is not None:
                await self.invoice_service.sync_from_stripe(
                    owner=owner,
                    stripe_id=stripe_inv_id,
                    amount=amount,
                    currency=currency,
                    status=pay_status,
                    period=period,
                    pdf_key=str(pdf_key) if pdf_key else None,
                )
            if owner and self.dunning_service is not None:
                if event_type == "invoice.paid":
                    self.dunning_service.record_payment_succeeded(owner)
                else:
                    self.dunning_service.record_payment_failed(owner)
            return "processed"

        if event_type in {
            "customer.subscription.updated",
            "customer.subscription.deleted",
        }:
            sub_id = str(obj.get("id") or "")
            last_ts = self._sub_timestamps.get(sub_id, -1)
            if created_ts < last_ts:
                return "ignored"
            self._sub_timestamps[sub_id] = created_ts
            if self.on_subscription_event is not None:
                await self.on_subscription_event(event_type, obj)
            return "processed"

        return "ignored"


__all__ = ["StripeWebhookHandler", "WebhookResult", "verify_stripe_signature"]
