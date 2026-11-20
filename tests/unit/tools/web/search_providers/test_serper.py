"""Unit tests for packages/tools/web/search_providers/serper.py."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from packages.tools.web.search_providers.base import SearchError
from packages.tools.web.search_providers.serper import (
    SERPER_ENDPOINT,
    SerperSearchProvider,
)


@pytest.mark.asyncio
async def test_serper_maps_organic_results_and_headers() -> None:
    """Sends X-API-KEY + tbs recency and normalizes organic hits."""
    provider = SerperSearchProvider(api_key="serper-test-key")
    assert provider.is_configured() is True

    with respx.mock(assert_all_called=True) as mock:
        route = mock.post(SERPER_ENDPOINT).mock(
            return_value=httpx.Response(
                200,
                json={
                    "organic": [
                        {
                            "title": "Serper Result",
                            "link": "https://serper.example/item",
                            "snippet": "Organic summary text.",
                            "date": "2 days ago",
                        }
                    ]
                },
            )
        )
        results = await provider.search(
            "thai news",
            num_results=4,
            lang="th-TH",
            recency="week",
            domains=["news.example"],
        )

    assert len(results) == 1
    assert results[0].url == "https://serper.example/item"
    assert results[0].snippet == "Organic summary text."
    assert results[0].date == "2 days ago"
    req = route.calls[0].request
    assert req.headers["x-api-key"] == "serper-test-key"
    body = json.loads(req.content.decode("utf-8"))
    assert body["tbs"] == "qdr:w"
    assert body["hl"] == "th"
    assert "site:news.example" in body["q"]


@pytest.mark.asyncio
async def test_serper_error_maps_to_search_error() -> None:
    """Maps non-2xx responses and missing API key to SearchError."""
    with pytest.raises(SearchError):
        await SerperSearchProvider(api_key="").search("q")

    provider = SerperSearchProvider(api_key="serper-test-key")
    with respx.mock(assert_all_called=True) as mock:
        mock.post(SERPER_ENDPOINT).mock(return_value=httpx.Response(500))
        with pytest.raises(SearchError) as exc_info:
            await provider.search("q")
    assert exc_info.value.provider == "serper"
    assert exc_info.value.status_code == 500
