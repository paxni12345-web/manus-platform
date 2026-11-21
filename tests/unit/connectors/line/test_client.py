"""Unit tests for LineClient HTTP mapping and pagination."""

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
from packages.connectors.line.client import DEFAULT_LINE_BASE_URL, LineClient


@pytest.mark.asyncio
async def test_line_client_followers_pagination() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_LINE_BASE_URL}/followers/ids").mock(
            side_effect=[
                httpx.Response(200, json={"userIds": ["U1"], "next": "n2"}),
                httpx.Response(200, json={"userIds": ["U2"]}),
            ]
        )
        client = LineClient(access_token="line_tok")
        ids = await client.list_follower_ids(limit=10)
        await client.aclose()
    assert ids == ["U1", "U2"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "exc_cls"),
    [
        (401, TokenExpiredError),
        (403, ScopeInsufficientError),
        (429, RateLimitedError),
        (500, ProviderDownError),
    ],
)
async def test_line_client_error_mapping(status: int, exc_cls: type[Exception]) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_LINE_BASE_URL}/profile/U1").mock(
            return_value=httpx.Response(status, json={"message": "err"})
        )
        http = ConnectorHttpClient(connector_id="line", max_retries=0)
        client = LineClient(access_token="line_tok", http_client=http)
        with pytest.raises(exc_cls):
            await client.get_profile("U1")
        await http.aclose()
