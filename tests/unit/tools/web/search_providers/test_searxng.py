"""Unit tests for packages/tools/web/search_providers/searxng.py."""

from __future__ import annotations

import httpx
import pytest
import respx

from packages.contracts.errors import ErrorCode
from packages.tools.web.search_providers.base import SearchError
from packages.tools.web.search_providers.searxng import SearxngSearchProvider


@pytest.mark.asyncio
async def test_searxng_parses_json_results_and_params() -> None:
    """Sends format=json, lang, categories, recency, domains and normalizes hits."""
    provider = SearxngSearchProvider(
        base_url="http://searxng.local:8080",
        lang="th-TH",
        categories="general,science",
        secret_key="internal-searxng-secret",
    )
    assert provider.is_configured() is True

    with respx.mock(assert_all_called=True) as mock:
        route = mock.get("http://searxng.local:8080/search").mock(
            return_value=httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "title": "Python 3.14 Docs",
                            "url": "https://docs.python.org/3.14/",
                            "content": "Official Python release documentation.",
                            "publishedDate": "2026-01-10",
                            "engine": "duckduckgo",
                        },
                        {
                            "title": "Second Result",
                            "url": "https://example.org/2",
                            "content": "Extra context.",
                        },
                    ]
                },
            )
        )
        results = await provider.search(
            "python docs",
            num_results=1,
            recency="week",
            domains=["docs.python.org"],
        )

    assert len(results) == 1
    assert results[0].title == "Python 3.14 Docs"
    assert results[0].url == "https://docs.python.org/3.14/"
    assert results[0].snippet == "Official Python release documentation."
    assert results[0].date == "2026-01-10"
    assert results[0].engine == "duckduckgo"

    req = route.calls[0].request
    assert req.url.params["format"] == "json"
    assert req.url.params["language"] == "th-TH"
    assert req.url.params["categories"] == "general,science"
    assert req.url.params["time_range"] == "week"
    assert "site:docs.python.org" in req.url.params["q"]
    assert req.headers["authorization"] == "Bearer internal-searxng-secret"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(
            200,
            text="<html><body>SearXNG HTML</body></html>",
            headers={"content-type": "text/html"},
        ),
        httpx.Response(403, text="JSON output disabled"),
    ],
)
async def test_searxng_raises_explicit_error_when_format_json_disabled(
    response: httpx.Response,
) -> None:
    """Raises explicit SearchError naming format=json when HTML or 403 is returned."""
    provider = SearxngSearchProvider(base_url="http://searxng.local:8080")
    with respx.mock(assert_all_called=True) as mock:
        mock.get("http://searxng.local:8080/search").mock(return_value=response)
        with pytest.raises(SearchError) as exc_info:
            await provider.search("test")

    assert exc_info.value.provider == "searxng"
    assert "format=json" in exc_info.value.message
    assert exc_info.value.retryable is False


@pytest.mark.asyncio
async def test_searxng_unconfigured_and_timeout_errors() -> None:
    """Rejects unconfigured URL and maps httpx timeouts to ToolTimeout error code."""
    unconfigured = SearxngSearchProvider(base_url="")
    assert unconfigured.is_configured() is False
    with pytest.raises(SearchError):
        await unconfigured.search("hello")

    provider = SearxngSearchProvider(
        base_url="http://searxng.local:8080", timeout_s=2.0
    )
    with respx.mock(assert_all_called=True) as mock:
        mock.get("http://searxng.local:8080/search").mock(
            side_effect=httpx.ReadTimeout("timed out")
        )
        with pytest.raises(SearchError) as exc_info:
            await provider.search("hello")
    assert exc_info.value.code == ErrorCode.TOOL_TIMEOUT
    assert exc_info.value.retryable is True
