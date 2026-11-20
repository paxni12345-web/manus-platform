"""Brave Web Search API fallback provider.

Callers: packages/tools/web_search/tool.py and unit tests.
Constraints: Uses BRAVE_SEARCH_API_KEY via SearchSettings; never logs secrets.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final

import httpx

from packages.config.settings import SearchSettings
from packages.tools.web.search_providers.base import (
    SearchError,
    SearchResult,
    apply_domain_filter,
    normalize_date,
    perform_json_request,
)

BRAVE_ENDPOINT: Final[str] = "https://api.search.brave.com/res/v1/web/search"
_FRESHNESS_MAP: Final[dict[str, str]] = {
    "day": "pd",
    "week": "pw",
    "month": "pm",
    "year": "py",
}


class BraveSearchProvider:
    """Brave Web Search REST API provider."""

    def __init__(
        self,
        *,
        settings: SearchSettings | None = None,
        api_key: str | None = None,
        timeout_s: float | None = None,
        endpoint: str = BRAVE_ENDPOINT,
        client_factory: Callable[[], httpx.AsyncClient] | None = None,
    ) -> None:
        cfg = settings or SearchSettings()
        if api_key is not None:
            self._api_key: str | None = api_key.strip() or None
        elif cfg.brave_search_api_key is not None:
            self._api_key = cfg.brave_search_api_key.get_secret_value().strip() or None
        else:
            self._api_key = None
        self._timeout_s = float(timeout_s if timeout_s is not None else cfg.timeout_s)
        self._endpoint = endpoint
        self._client_factory = client_factory

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return "brave"

    def is_configured(self) -> bool:
        """Return True when Brave Search API key is configured."""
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
        """Query Brave Web Search API and return normalized SearchResult list."""
        del categories
        if not self._api_key:
            raise SearchError(
                "BRAVE_SEARCH_API_KEY is not configured",
                provider=self.name,
                retryable=False,
            )

        params: dict[str, Any] = {
            "q": apply_domain_filter(query, domains),
            "count": max(1, min(num_results, 20)),
        }
        if lang:
            params["search_lang"] = lang.split("-", maxsplit=1)[0].lower()
        if recency and (freshness := _FRESHNESS_MAP.get(recency.strip().lower())):
            params["freshness"] = freshness

        headers = {
            "Accept": "application/json",
            "X-Subscription-Token": self._api_key,
        }
        client = self._client_factory() if self._client_factory else None
        try:
            _, _, payload = await perform_json_request(
                provider=self.name,
                method="GET",
                url=self._endpoint,
                timeout_s=self._timeout_s,
                params=params,
                headers=headers,
                client=client,
            )
        finally:
            if client is not None:
                await client.aclose()

        raw_items = (
            payload.get("web", {}).get("results", [])
            if isinstance(payload, dict) and isinstance(payload.get("web"), dict)
            else []
        )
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
                        item.get("description") or item.get("snippet") or ""
                    ).strip(),
                    date=normalize_date(item.get("page_age") or item.get("age")),
                    engine=self.name,
                )
            )
            if len(results) >= num_results:
                break
        return results


__all__ = ["BRAVE_ENDPOINT", "BraveSearchProvider"]
