"""Unit tests for GoogleDriveClient HTTP mapping and pagination."""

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
from packages.connectors.google_drive.client import (
    DEFAULT_GDRIVE_BASE_URL,
    GoogleDriveClient,
)
from packages.connectors.http import ConnectorHttpClient


@pytest.mark.asyncio
async def test_gdrive_client_search_pagination() -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GDRIVE_BASE_URL}/files").mock(
            side_effect=[
                httpx.Response(
                    200,
                    json={
                        "files": [{"id": "f1", "name": "doc1.txt"}],
                        "nextPageToken": "p2",
                    },
                ),
                httpx.Response(
                    200,
                    json={"files": [{"id": "f2", "name": "doc2.txt"}]},
                ),
            ]
        )
        client = GoogleDriveClient(access_token="tok")
        files = await client.search_files("name contains 'doc'", page_size=10)
        await client.aclose()
    assert [f.id for f in files] == ["f1", "f2"]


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
async def test_gdrive_client_error_mapping(
    status: int, exc_cls: type[Exception]
) -> None:
    with respx.mock(assert_all_called=True) as mock:
        mock.get(f"{DEFAULT_GDRIVE_BASE_URL}/files/f1").mock(
            return_value=httpx.Response(status, json={"error": "err"})
        )
        http = ConnectorHttpClient(connector_id="google_drive", max_retries=0)
        client = GoogleDriveClient(access_token="tok", http_client=http)
        with pytest.raises(exc_cls):
            await client.read_file("f1")
        await http.aclose()
