"""Unit tests for packages/tools/web/search_providers/tavily.py."""

from __future__ import annotations

import json

import httpx
import pytest
import respx

from packages.tools.web.search_providers.base import SearchError
from packages.tools.web.search_providers.tavily import (
    TAVILY_ENDPOINT,
    TavilySearchProvider,
)


@pytest.mark.asyncio
async def test_tavily_posts_payload_and_maps_results() -> None:
    """Sends include_domains/days JSON body and normalizes Tavily results."""
    provider = TavilySearchProvider(api_key="tavily-test-key")
    assert provider.is_configured() is True

    with respx.mock(assert_all_called=True) as mock:
        route = mock.post(TAVILY_ENDPOINT).mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "title": "Tavily Doc",
                            "url": "https://docs.example.org/tavily",
                            "content": "Concise extracted snippet.",
                            "published_date": "2026-03-14",
                        }
                    ]
                },
            )
        )
        results = await provider.search(
            "agent tools",
            num_results=3,
            recency="month",
            domains=["docs.example.org"],
        )

    assert len(results) == 1
    assert results[0].to_dict() == {
        "title": "Tavily Doc",
        "url": "https://docs.example.org/tavily",
        "snippet": "Concise extracted snippet.",
        "date": "2026-03-14",
    }
    sent = json.loads(route.calls[0].request.content.decode("utf-8"))
    assert sent["api_key"] == "tavily-test-key"
    assert sent["days"] == 30
    assert sent["include_domains"] == ["docs.example.org"]


@pytest.mark.asyncio
async def test_tavily_error_maps_to_search_error() -> None:
    """Maps 503 upstream failure to retryable SearchError."""
    provider = TavilySearchProvider(api_key="tavily-test-key")
    with respx.mock(assert_all_called=True) as mock:
        mock.post(TAVILY_ENDPOINT).mock(return_value=httpx.Response(503))
        with pytest.raises(SearchError) as exc_info:
            await provider.search("test")
    assert exc_info.value.provider == "tavily"
    assert exc_info.value.retryable is True
