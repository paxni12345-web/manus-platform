"""Unit tests for `OutlookClient` HTTP handling and error mapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.errors import (
    ProviderDownError,
    RateLimitedError,
    ScopeInsufficientError,
    TokenExpiredError,
)
from packages.connectors.http import ConnectorHttpClient
from packages.connectors.outlook.client import DEFAULT_OUTLOOK_BASE_URL, OutlookClient


@pytest.mark.asyncio
async def test_outlook_client_success() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_OUTLOOK_BASE_URL}/messages").mock(
            side_effect=[
                httpx.Response(
                    200, json={"items": [{"id": "1", "name": "a"}], "next_cursor": "n2"}
                ),
                httpx.Response(200, json={"items": [{"id": "2", "name": "b"}]}),
            ]
        )
        client = OutlookClient(access_token="tok-ok")
        items = await client.list_items("GET", "messages", limit=10)
        assert len(items) == 2
        await client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "exc_cls"),
    [
        (401, TokenExpiredError),
        (403, ScopeInsufficientError),
        (429, RateLimitedError),
        (503, ProviderDownError),
    ],
)
async def test_outlook_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_OUTLOOK_BASE_URL}/messages").mock(
            return_value=httpx.Response(status, json={"error": "fail"})
        )
        http = ConnectorHttpClient(connector_id="outlook", max_retries=0)
        client = OutlookClient(access_token="tok-ok", http_client=http)
        with pytest.raises(exc_cls):
            await client.list_items("GET", "messages")
        await http.aclose()
