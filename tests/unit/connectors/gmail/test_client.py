"""Unit tests for GmailClient HTTP mapping and pagination."""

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
from packages.connectors.gmail.client import DEFAULT_GMAIL_BASE_URL, GmailClient
from packages.connectors.http import ConnectorHttpClient


@pytest.mark.asyncio
async def test_gmail_client_search_pagination() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GMAIL_BASE_URL}/messages").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "messages": [{"id": "m1", "threadId": "t1"}],
                        "nextPageToken": "p2",
                    },
                ),
                httpx.Response(
                    200,
                    json={"messages": [{"id": "m2", "threadId": "t2"}]},
                ),
            ]
        )
        client = GmailClient(access_token="tok")
        items = await client.search_messages("from:boss", max_results=10)
        await client.aclose()
    assert [m.id for m in items] == ["m1", "m2"]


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
async def test_gmail_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GMAIL_BASE_URL}/messages/m1").mock(
            return_value=httpx.Response(status, json={"error": "err"})
        )
        http = ConnectorHttpClient(connector_id="gmail", max_retries=0)
        client = GmailClient(access_token="tok", http_client=http)
        with pytest.raises(exc_cls):
            await client.get_message("m1")
        await http.aclose()
