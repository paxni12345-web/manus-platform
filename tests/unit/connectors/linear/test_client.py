"""Unit tests for `LinearClient` HTTP handling and error mapping."""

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
from packages.connectors.linear.client import DEFAULT_LINEAR_BASE_URL, LinearClient


@pytest.mark.asyncio
async def test_linear_client_success() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.post(f"{DEFAULT_LINEAR_BASE_URL}/graphql").mock(
            side_effect=[
                httpx.Response(
                    200, json={"items": [{"id": "1", "name": "a"}], "next_cursor": "n2"}
                ),
                httpx.Response(200, json={"items": [{"id": "2", "name": "b"}]}),
            ]
        )
        client = LinearClient(access_token="tok-ok")
        items = await client.list_items("POST", "graphql", limit=10)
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
async def test_linear_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.post(f"{DEFAULT_LINEAR_BASE_URL}/graphql").mock(
            return_value=httpx.Response(status, json={"error": "fail"})
        )
        http = ConnectorHttpClient(connector_id="linear", max_retries=0)
        client = LinearClient(access_token="tok-ok", http_client=http)
        with pytest.raises(exc_cls):
            await client.list_items("POST", "graphql")
        await http.aclose()
