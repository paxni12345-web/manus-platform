"""Unit tests for `packages.billing.stripe.webhooks`."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from decimal import Decimal
from typing import Any

import pytest

from packages.billing.credits import CreditService
from packages.billing.dunning import DunningService, DunningStage
from packages.billing.invoices import InvoiceService
from packages.billing.stripe.webhooks import StripeWebhookHandler
from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.credit_ledger import CreditLedgerModel
from packages.db.models.invoice import InvoiceModel
from packages.db.models.stripe_event import StripeEventModel
from packages.db.repositories.credit_repo import CreditRepository
from packages.db.repositories.invoice_repo import InvoiceRepository
from packages.db.repositories.stripe_event_repo import StripeEventRepository


def _sign(payload: bytes, secret: str, ts: int) -> str:
    mac = hmac.new(
        secret.encode("utf-8"), f"{ts}.".encode() + payload, hashlib.sha256
    ).hexdigest()
    return f"t={ts},v1={mac}"


@pytest.mark.asyncio
async def test_webhook_bad_signature_duplicate_and_out_of_order() -> None:
    """Bad signature -> 401; duplicate event skipped; stale sub event ignored."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        tables: tuple[Any, ...] = (
            CreditLedgerModel,
            InvoiceModel,
            StripeEventModel,
        )
        for mdl in tables:
            await conn.run_sync(mdl.__table__.create)
    factory = create_session_factory(engine)
    secret = "whsec_test_secret"
    sub_events: list[str] = []

    async def _on_sub(ev_type: str, obj: dict[str, Any]) -> None:
        sub_events.append(f"{ev_type}:{obj.get('status')}")

    try:
        async with factory() as session:
            credits = CreditService(CreditRepository(session))
            invoices = InvoiceService(InvoiceRepository(session))
            dunning = DunningService()
            handler = StripeWebhookHandler(
                webhook_secret=secret,
                event_repo=StripeEventRepository(session),
                credit_service=credits,
                invoice_service=invoices,
                dunning_service=dunning,
                on_subscription_event=_on_sub,
            )

            now = int(time.time())
            checkout_payload = json.dumps(
                {
                    "id": "evt_chk_1",
                    "type": "checkout.session.completed",
                    "created": now,
                    "data": {
                        "object": {
                            "id": "cs_1",
                            "metadata": {"owner": "u1", "credits": "500"},
                        }
                    },
                }
            ).encode("utf-8")

            # Bad signature -> 401
            with pytest.raises(AppError) as bad_sig:
                await handler.handle(checkout_payload, f"t={now},v1=deadbeef", now=now)
            assert bad_sig.value.code == ErrorCode.AUTH_UNAUTHORIZED

            # Valid delivery + duplicate replay
            r1 = await handler.handle(
                checkout_payload, _sign(checkout_payload, secret, now), now=now
            )
            r2 = await handler.handle(
                checkout_payload, _sign(checkout_payload, secret, now), now=now
            )
            assert r1.status == "processed"
            assert r2.status == "duplicate"
            assert (await credits.balance("u1")).available == Decimal("500")

            # Out-of-order subscription events: newer (t+10) arrives before older (t+5)
            newer = json.dumps(
                {
                    "id": "evt_sub_new",
                    "type": "customer.subscription.deleted",
                    "created": now + 10,
                    "data": {"object": {"id": "sub_1", "status": "canceled"}},
                }
            ).encode("utf-8")
            older = json.dumps(
                {
                    "id": "evt_sub_old",
                    "type": "customer.subscription.updated",
                    "created": now + 5,
                    "data": {"object": {"id": "sub_1", "status": "active"}},
                }
            ).encode("utf-8")
            assert (
                await handler.handle(newer, _sign(newer, secret, now), now=now)
            ).status == "processed"
            assert (
                await handler.handle(older, _sign(older, secret, now), now=now)
            ).status == "ignored"
            assert sub_events == ["customer.subscription.deleted:canceled"]

            # invoice.payment_failed -> dunning warned -> invoice.paid -> ok
            fail_p = json.dumps(
                {
                    "id": "evt_inv_fail",
                    "type": "invoice.payment_failed",
                    "created": now,
                    "data": {
                        "object": {
                            "id": "in_1",
                            "amount_due": 2000,
                            "currency": "usd",
                            "metadata": {"owner": "u1"},
                        }
                    },
                }
            ).encode("utf-8")
            await handler.handle(fail_p, _sign(fail_p, secret, now), now=now)
            assert dunning.get_state("u1").stage == DunningStage.warned

            await session.commit()
    finally:
        await close_engine(engine)
