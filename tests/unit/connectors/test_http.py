"""Unit tests for `packages.connectors.http`."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.errors import ProviderDownError, RateLimitedError
from packages.connectors.http import ConnectorHttpClient, redact_headers


def test_redact_headers_masks_authorization() -> None:
    redacted = redact_headers(
        {"Authorization": "Bearer secret-123", "Content-Type": "application/json"}
    )
    assert redacted["Authorization"] == "[REDACTED]"
    assert redacted["Content-Type"] == "application/json"


@pytest.mark.asyncio
@respx.mock
async def test_http_client_retries_get_and_maps_rate_limit() -> None:
    route = respx.get("https://api.example.com/items").mock(
        side_effect=[
            httpx.Response(503),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    client = ConnectorHttpClient(connector_id="example", max_retries=1)
    try:
        resp = await client.request(
            "GET",
            "https://api.example.com/items",
            headers={"Authorization": "Bearer tok"},
        )
        assert resp.json() == {"ok": True}
        assert route.call_count == 2

        respx.post("https://api.example.com/items").mock(
            return_value=httpx.Response(429, headers={"Retry-After": "15"})
        )
        with pytest.raises(RateLimitedError) as exc_info:
            await client.request("POST", "https://api.example.com/items")
        assert exc_info.value.retry_after_s == 15.0

        respx.post("https://api.example.com/fail").mock(
            return_value=httpx.Response(502)
        )
        with pytest.raises(ProviderDownError):
            await client.request("POST", "https://api.example.com/fail")
    finally:
        await client.aclose()
