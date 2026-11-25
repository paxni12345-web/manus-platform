"""Unit tests for `GoogleDocsClient` HTTP handling and error mapping."""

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
from packages.connectors.google_docs.client import (
    DEFAULT_GOOGLE_DOCS_BASE_URL,
    GoogleDocsClient,
)
from packages.connectors.http import ConnectorHttpClient


@pytest.mark.asyncio
async def test_google_docs_client_success() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GOOGLE_DOCS_BASE_URL}/documents/d1").mock(
            return_value=httpx.Response(200, json={"id": "1", "title": "ok"})
        )
        client = GoogleDocsClient(access_token="tok-ok")
        data = await client.request_json("GET", "documents/d1")
        assert data["id"] == "1"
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
async def test_google_docs_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GOOGLE_DOCS_BASE_URL}/documents/d1").mock(
            return_value=httpx.Response(status, json={"error": "fail"})
        )
        http = ConnectorHttpClient(connector_id="google_docs", max_retries=0)
        client = GoogleDocsClient(access_token="tok-ok", http_client=http)
        with pytest.raises(exc_cls):
            await client.request_json("GET", "documents/d1")
        await http.aclose()
