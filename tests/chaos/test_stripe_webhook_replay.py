"""Chaos test: replayed and reordered Stripe webhooks preserve ledger balance."""

from __future__ import annotations

import asyncio
import json
import random
from decimal import Decimal

import pytest

from packages.contracts.billing import PaymentStatus, net_ledger_delta
from tests.fixtures.servers.fake_stripe import (
    build_reordered_and_duplicate_events,
    build_webhook_event,
    sign_stripe_webhook,
)
from tests.integration.test_stripe_webhook_idempotency import IdempotentWebhookProcessor


@pytest.mark.asyncio
async def test_chaos_stripe_webhook_replay_and_reordering() -> None:
    secret = "whsec_chaos"
    base_events = build_reordered_and_duplicate_events(
        owner="chaos_owner",
        invoice_id="in_chaos_1",
        amount_paid_cents=5000,
    )
    extra_paid = build_webhook_event(
        "invoice.paid",
        {
            "id": "in_chaos_2",
            "customer": "cus_chaos",
            "amount_paid": 1000,
            "currency": "usd",
            "status": "paid",
            "metadata": {"owner": "chaos_owner", "credits": "500"},
        },
        event_id="evt_paid_in_chaos_2",
        created=3000,
    )
    stream = base_events * 3 + [extra_paid, extra_paid]
    rng = random.Random(42)  # noqa: S311
    rng.shuffle(stream)

    proc = IdempotentWebhookProcessor(secret=secret)

    async def deliver(evt: dict[str, object], delay_ticks: int) -> None:
        for _ in range(delay_ticks):
            await asyncio.sleep(0)
        raw = json.dumps(evt).encode("utf-8")
        sig = sign_stripe_webhook(raw, secret=secret)
        proc.process(raw, sig)

    await asyncio.gather(*(deliver(evt, idx % 3) for idx, evt in enumerate(stream)))

    assert proc.invoices["in_chaos_1"].status == PaymentStatus.paid
    assert proc.invoices["in_chaos_2"].status == PaymentStatus.paid
    # 2000 + 500 = 2500 credits granted exactly once each despite 3x replays + shuffling
    assert net_ledger_delta(proc.ledger) == Decimal("2500")
