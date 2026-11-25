"""Integration tests for Stripe webhook signature verification, dedup, and ordering."""

from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import pytest

from packages.contracts.billing import (
    Invoice,
    LedgerEntry,
    LedgerKind,
    PaymentStatus,
    net_ledger_delta,
)
from tests.fixtures.servers.fake_stripe import (
    build_reordered_and_duplicate_events,
    sign_stripe_webhook,
)


@dataclass
class IdempotentWebhookProcessor:
    """Offline webhook processor verifying HMAC signatures, dedup, and precedence."""

    secret: str
    seen_event_ids: set[str] = field(default_factory=set)
    invoices: dict[str, Invoice] = field(default_factory=dict)
    ledger: list[LedgerEntry] = field(default_factory=list)

    def verify_signature(self, payload: bytes, sig_header: str) -> None:
        parts = dict(
            item.split("=", 1) for item in sig_header.split(",") if "=" in item
        )
        ts = parts.get("t")
        v1 = parts.get("v1")
        if not ts or not v1:
            raise ValueError("Missing Stripe-Signature components")
        signed = f"{ts}.".encode() + payload
        expected = hmac.new(
            self.secret.encode("utf-8"), signed, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, v1):
            raise ValueError("Invalid Stripe-Signature")

    def process(self, payload: bytes, sig_header: str) -> bool:
        self.verify_signature(payload, sig_header)
        event: dict[str, Any] = json.loads(payload.decode("utf-8"))
        eid = str(event["id"])
        if eid in self.seen_event_ids:
            return False
        self.seen_event_ids.add(eid)

        etype = str(event["type"])
        obj: dict[str, Any] = event["data"]["object"]
        inv_id = str(obj["id"])
        owner = str(obj.get("metadata", {}).get("owner", "unknown"))

        if etype == "invoice.created":
            if inv_id not in self.invoices:
                self.invoices[inv_id] = Invoice(
                    owner=owner,
                    stripe_id=inv_id,
                    amount=Decimal(obj.get("amount_due", 0)) / Decimal("100"),
                    currency=str(obj.get("currency", "usd")),
                    status=PaymentStatus.pending,
                    period="2026-11",
                )
        elif etype == "invoice.paid":
            amount_usd = Decimal(obj.get("amount_paid", 0)) / Decimal("100")
            self.invoices[inv_id] = Invoice(
                owner=owner,
                stripe_id=inv_id,
                amount=amount_usd,
                currency=str(obj.get("currency", "usd")),
                status=PaymentStatus.paid,
                period="2026-11",
            )
            credits_raw = obj.get("metadata", {}).get("credits")
            if credits_raw:
                self.ledger.append(
                    LedgerEntry(
                        owner=owner,
                        kind=LedgerKind.grant,
                        amount=Decimal(str(credits_raw)),
                        ref=f"stripe:{eid}",
                    )
                )
        return True


def test_stripe_webhook_dedup_and_out_of_order_events() -> None:
    secret = "whsec_test_secret"
    proc = IdempotentWebhookProcessor(secret=secret)
    events = build_reordered_and_duplicate_events(
        owner="owner_x",
        invoice_id="in_order_1",
        amount_paid_cents=2000,
    )

    applied_flags: list[bool] = []
    for evt in events:
        raw = json.dumps(evt).encode("utf-8")
        sig = sign_stripe_webhook(raw, secret=secret)
        applied_flags.append(proc.process(raw, sig))

    assert applied_flags == [True, True, False]
    assert proc.invoices["in_order_1"].status == PaymentStatus.paid
    assert net_ledger_delta(proc.ledger) == Decimal("2000")

    with pytest.raises(ValueError, match="Invalid Stripe-Signature"):
        proc.process(json.dumps(events[0]).encode("utf-8"), "t=123,v1=bad")
