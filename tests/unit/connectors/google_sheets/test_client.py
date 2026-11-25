"""Unit tests for `GoogleSheetsClient` HTTP handling and error mapping."""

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
from packages.connectors.google_sheets.client import (
    DEFAULT_GOOGLE_SHEETS_BASE_URL,
    GoogleSheetsClient,
)
from packages.connectors.http import ConnectorHttpClient


@pytest.mark.asyncio
async def test_google_sheets_client_success() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GOOGLE_SHEETS_BASE_URL}/spreadsheets/s1/values/A1:B2").mock(
            return_value=httpx.Response(200, json={"id": "1", "title": "ok"})
        )
        client = GoogleSheetsClient(access_token="tok-ok")
        data = await client.request_json("GET", "spreadsheets/s1/values/A1:B2")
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
async def test_google_sheets_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GOOGLE_SHEETS_BASE_URL}/spreadsheets/s1/values/A1:B2").mock(
            return_value=httpx.Response(status, json={"error": "fail"})
        )
        http = ConnectorHttpClient(connector_id="google_sheets", max_retries=0)
        client = GoogleSheetsClient(access_token="tok-ok", http_client=http)
        with pytest.raises(exc_cls):
            await client.request_json("GET", "spreadsheets/s1/values/A1:B2")
        await http.aclose()
