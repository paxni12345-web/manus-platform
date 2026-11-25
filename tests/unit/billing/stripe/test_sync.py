"""Unit tests for `packages.billing.stripe.sync`."""

from __future__ import annotations

import json
from decimal import Decimal

import httpx
import pytest

from packages.billing.stripe.client import StripeClient
from packages.billing.stripe.sync import LocalSubscriptionSnapshot, StripeSyncService


@pytest.mark.asyncio
async def test_stripe_sync_reports_status_and_invoice_discrepancies() -> None:
    """Mismatched subscription status and paid invoice totals are reported."""

    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/subscriptions/sub_1":
            return httpx.Response(
                200, content=json.dumps({"id": "sub_1", "status": "past_due"})
            )
        if request.url.path == "/v1/invoices":
            return httpx.Response(
                200,
                content=json.dumps(
                    {"data": [{"id": "in_1", "status": "paid", "amount_paid": 2000}]}
                ),
            )
        return httpx.Response(404, content=json.dumps({}))

    async_client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    client = StripeClient("sk_test_123", http_client=async_client)
    sync = StripeSyncService(client)

    try:
        report = await sync.reconcile_subscriptions(
            [
                LocalSubscriptionSnapshot(
                    owner="u1",
                    stripe_subscription_id="sub_1",
                    status="active",
                    customer_id="cus_1",
                )
            ],
            local_paid_invoice_totals={"u1": Decimal("10.00")},
        )
        assert report.checked_subscriptions == 1
        assert report.is_clean is False
        kinds = {d.kind for d in report.discrepancies}
        assert kinds == {"subscription_status_mismatch", "invoice_total_mismatch"}
    finally:
        await async_client.aclose()
