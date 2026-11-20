"""Unit tests for packages/tools/web/search_providers/brave.py."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.contracts.errors import ErrorCode
from packages.tools.web.search_providers.base import SearchError
from packages.tools.web.search_providers.brave import (
    BRAVE_ENDPOINT,
    BraveSearchProvider,
)


@pytest.mark.asyncio
async def test_brave_maps_results_and_headers() -> None:
    """Sends X-Subscription-Token + freshness and normalizes web.results items."""
    provider = BraveSearchProvider(api_key="brave-test-key")
    assert provider.is_configured() is True

    with respx.mock(assert_all_called=True) as mock:
        route = mock.get(BRAVE_ENDPOINT).mock(
            return_value=httpx.Response(
                200,
                json={
                    "web": {
                        "results": [
                            {
                                "title": "Brave Hit",
                                "url": "https://brave.example/hit",
                                "description": "Fast search hit.",
                                "page_age": "2026-02-01T00:00:00Z",
                            }
                        ]
                    }
                },
            )
        )
        results = await provider.search(
            "llm routing", num_results=5, lang="en-US", recency="day"
        )

    assert len(results) == 1
    assert results[0].title == "Brave Hit"
    assert results[0].url == "https://brave.example/hit"
    assert results[0].snippet == "Fast search hit."
    assert results[0].date == "2026-02-01T00:00:00Z"
    req = route.calls[0].request
    assert req.headers["x-subscription-token"] == "brave-test-key"
    assert req.url.params["freshness"] == "pd"
    assert req.url.params["search_lang"] == "en"


@pytest.mark.asyncio
async def test_brave_maps_http_errors_to_search_error() -> None:
    """Maps 429 and unconfigured key states into SearchError cleanly."""
    with pytest.raises(SearchError):
        await BraveSearchProvider(api_key="").search("q")

    provider = BraveSearchProvider(api_key="brave-test-key")
    with respx.mock(assert_all_called=True) as mock:
        mock.get(BRAVE_ENDPOINT).mock(
            return_value=httpx.Response(429, text="Too Many Requests")
        )
        with pytest.raises(SearchError) as exc_info:
            await provider.search("q")
    assert exc_info.value.code == ErrorCode.RATE_LIMITED
    assert exc_info.value.status_code == 429
    assert exc_info.value.retryable is True
