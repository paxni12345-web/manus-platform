"""Unit tests for NotionClient HTTP mapping and pagination."""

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
from packages.connectors.notion.client import DEFAULT_NOTION_BASE_URL, NotionClient


@pytest.mark.asyncio
async def test_notion_client_search_pagination() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.post(f"{DEFAULT_NOTION_BASE_URL}/search").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "results": [{"id": "p1", "object": "page"}],
                        "has_more": True,
                        "next_cursor": "c2",
                    },
                ),
                httpx.Response(
                    200,
                    json={
                        "results": [{"id": "p2", "object": "page"}],
                        "has_more": False,
                    },
                ),
            ]
        )
        client = NotionClient(access_token="secret_tok")
        pages = await client.search("roadmap", page_size=10)
        await client.aclose()
    assert [p.id for p in pages] == ["p1", "p2"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "exc_cls"),
    [
        (401, TokenExpiredError),
        (403, ScopeInsufficientError),
        (429, RateLimitedError),
        (502, ProviderDownError),
    ],
)
async def test_notion_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_NOTION_BASE_URL}/pages/p1").mock(
            return_value=httpx.Response(status, json={"message": "err"})
        )
        http = ConnectorHttpClient(connector_id="notion", max_retries=0)
        client = NotionClient(access_token="secret_tok", http_client=http)
        with pytest.raises(exc_cls):
            await client.read_page("p1")
        await http.aclose()
