"""Unit tests for `packages.billing.stripe.checkout`."""

from __future__ import annotations

import json
from decimal import Decimal
from urllib.parse import parse_qs

import httpx
import pytest

from packages.billing.stripe.checkout import create_checkout_session
from packages.billing.stripe.client import StripeClient


@pytest.mark.asyncio
async def test_checkout_session_returns_url_and_binds_owner_metadata() -> None:
    """Checkout returns session URL and sends metadata[owner] in request."""
    captured_forms: list[dict[str, list[str]]] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_forms.append(parse_qs(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            content=json.dumps(
                {
                    "id": "cs_test_99",
                    "url": "https://checkout.stripe.com/c/pay/cs_test_99",
                }
            ),
        )

    async_client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    client = StripeClient("sk_test_123", http_client=async_client)
    try:
        res = await create_checkout_session(
            client,
            owner="user_42",
            mode="payment",
            success_url="https://app.test/success",
            cancel_url="https://app.test/cancel",
            credits_to_grant=Decimal("1000"),
        )
        assert res.id == "cs_test_99"
        assert res.url == "https://checkout.stripe.com/c/pay/cs_test_99"
        assert res.metadata["owner"] == "user_42"
        assert captured_forms[0]["metadata[owner]"] == ["user_42"]
        assert captured_forms[0]["metadata[credits]"] == ["1000"]
    finally:
        await async_client.aclose()
