"""Tavily Search API fallback provider.

Callers: packages/tools/web_search/tool.py and unit tests.
Constraints: Uses TAVILY_API_KEY via SearchSettings; never logs secrets.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

import httpx

from packages.config.settings import SearchSettings
from packages.tools.web.search_providers.base import (
    SearchError,
    SearchResult,
    normalize_date,
    perform_json_request,
)

TAVILY_ENDPOINT: Final[str] = "https://api.tavily.com/search"
_RECENCY_DAYS: Final[dict[str, int]] = {"day": 1, "week": 7, "month": 30, "year": 365}


class TavilySearchProvider:
    """Tavily Search REST API provider."""

    def __init__(
        self,
        *,
        settings: SearchSettings | None = None,
        api_key: str | None = None,
        timeout_s: float | None = None,
        endpoint: str = TAVILY_ENDPOINT,
        client_factory: Callable[[], httpx.AsyncClient] | None = None,
    ) -> None:
        cfg = settings or SearchSettings()
        if api_key is not None:
            self._api_key: str | None = api_key.strip() or None
        elif cfg.tavily_api_key is not None:
            self._api_key = cfg.tavily_api_key.get_secret_value().strip() or None
        else:
            self._api_key = None
        self._timeout_s = float(timeout_s if timeout_s is not None else cfg.timeout_s)
        self._endpoint = endpoint
        self._client_factory = client_factory

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return "tavily"

    def is_configured(self) -> bool:
        """Return True when Tavily API key is configured."""
        return bool(self._api_key)

    async def search(
        self,
        query: str,
        *,
        num_results: int = 10,
        lang: str | None = None,
        categories: str | None = None,
        recency: str | None = None,
        domains: list[str] | None = None,
    ) -> list[SearchResult]:
        """Query Tavily Search API and return normalized SearchResult list."""
        del lang, categories
        if not self._api_key:
            raise SearchError(
                "TAVILY_API_KEY is not configured",
                provider=self.name,
                retryable=False,
            )

        body: dict[str, Any] = {
            "api_key": self._api_key,
            "query": query,
            "search_depth": "basic",
            "max_results": max(1, min(num_results, 20)),
        }
        if recency and (days := _RECENCY_DAYS.get(recency.strip().lower())):
            body["days"] = days
        if domains:
            clean_domains = [d.strip().lstrip(".") for d in domains if d and d.strip()]
            if clean_domains:
                body["include_domains"] = clean_domains

        client = self._client_factory() if self._client_factory else None
        try:
            _, _, payload = await perform_json_request(
                provider=self.name,
                method="POST",
                url=self._endpoint,
                timeout_s=self._timeout_s,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json_body=body,
                client=client,
            )
        finally:
            if client is not None:
                await client.aclose()

        raw_items = payload.get("results", []) if isinstance(payload, dict) else []
        results: list[SearchResult] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url", "")).strip()
            if not url:
                continue
            results.append(
                SearchResult(
                    title=str(item.get("title") or url).strip(),
                    url=url,
                    snippet=str(
                        item.get("content") or item.get("snippet") or ""
                    ).strip(),
                    date=normalize_date(item.get("published_date")),
                    engine=self.name,
                )
            )
            if len(results) >= num_results:
                break
        return results


__all__ = ["TAVILY_ENDPOINT", "TavilySearchProvider"]
