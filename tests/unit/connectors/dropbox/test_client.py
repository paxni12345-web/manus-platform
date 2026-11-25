"""Unit tests for `DropboxClient` HTTP handling and error mapping."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.connectors.dropbox.client import DEFAULT_DROPBOX_BASE_URL, DropboxClient
from packages.connectors.errors import (
    ProviderDownError,
    RateLimitedError,
    ScopeInsufficientError,
    TokenExpiredError,
)
from packages.connectors.http import ConnectorHttpClient


@pytest.mark.asyncio
async def test_dropbox_client_success() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.post(f"{DEFAULT_DROPBOX_BASE_URL}/files/search_v2").mock(
            side_effect=[
                httpx.Response(
                    200, json={"items": [{"id": "1", "name": "a"}], "next_cursor": "n2"}
                ),
                httpx.Response(200, json={"items": [{"id": "2", "name": "b"}]}),
            ]
        )
        client = DropboxClient(access_token="tok-ok")
        items = await client.list_items("POST", "files/search_v2", limit=10)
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
async def test_dropbox_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.post(f"{DEFAULT_DROPBOX_BASE_URL}/files/search_v2").mock(
            return_value=httpx.Response(status, json={"error": "fail"})
        )
        http = ConnectorHttpClient(connector_id="dropbox", max_retries=0)
        client = DropboxClient(access_token="tok-ok", http_client=http)
        with pytest.raises(exc_cls):
            await client.list_items("POST", "files/search_v2")
        await http.aclose()
