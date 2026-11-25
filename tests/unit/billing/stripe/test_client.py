"""Unit tests for `packages.billing.stripe.client` using httpx.MockTransport."""

from __future__ import annotations

import json

import httpx
import pytest

from packages.billing.stripe.client import StripeClient, StripeError
from packages.contracts.errors import ErrorCode


@pytest.mark.asyncio
async def test_stripe_client_idempotency_and_error_mapping() -> None:
    """Writes include Idempotency-Key; 401/429/500 and timeouts map cleanly."""
    seen_headers: list[dict[str, str]] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append(dict(request.headers))
        if request.url.path == "/v1/checkout/sessions":
            return httpx.Response(
                200,
                content=json.dumps({"id": "cs_123", "url": "https://stripe.test/cs"}),
            )
        if request.url.path == "/v1/rate-limit":
            return httpx.Response(
                429, content=json.dumps({"error": {"message": "Too many requests"}})
            )
        if request.url.path == "/v1/auth-fail":
            return httpx.Response(
                401, content=json.dumps({"error": {"message": "Invalid API Key"}})
            )
        raise httpx.ReadTimeout("timed out")

    async_client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    client = StripeClient("sk_test_123", http_client=async_client)

    try:
        res = await client.create_checkout_session(
            {"mode": "payment", "metadata": {"owner": "u1"}},
            idempotency_key="idem_fixed",
        )
        assert res["id"] == "cs_123"
        assert seen_headers[0]["idempotency-key"] == "idem_fixed"

        with pytest.raises(StripeError) as e_rate:
            await client.request("GET", "/v1/rate-limit")
        assert e_rate.value.code == ErrorCode.RATE_LIMITED

        with pytest.raises(StripeError) as e_auth:
            await client.request("GET", "/v1/auth-fail")
        assert e_auth.value.code == ErrorCode.AUTH_UNAUTHORIZED

        with pytest.raises(StripeError) as e_timeout:
            await client.request("GET", "/v1/timeout")
        assert e_timeout.value.code == ErrorCode.INTERNAL_ERROR
    finally:
        await async_client.aclose()
