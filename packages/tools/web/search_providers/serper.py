"""Serper Google Search API fallback provider.

Callers: packages/tools/web_search/tool.py and unit tests.
Constraints: Uses SERPER_API_KEY via SearchSettings; never logs secrets.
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

SERPER_ENDPOINT: Final[str] = "https://google.serper.dev/search"
_TBS_MAP: Final[dict[str, str]] = {
    "day": "qdr:d",
    "week": "qdr:w",
    "month": "qdr:m",
    "year": "qdr:y",
}


class SerperSearchProvider:
    """Serper Google Search REST API provider."""

    def __init__(
        self,
        *,
        settings: SearchSettings | None = None,
        api_key: str | None = None,
        timeout_s: float | None = None,
        endpoint: str = SERPER_ENDPOINT,
        client_factory: Callable[[], httpx.AsyncClient] | None = None,
    ) -> None:
        cfg = settings or SearchSettings()
        if api_key is not None:
            self._api_key: str | None = api_key.strip() or None
        elif cfg.serper_api_key is not None:
            self._api_key = cfg.serper_api_key.get_secret_value().strip() or None
        else:
            self._api_key = None
        self._timeout_s = float(timeout_s if timeout_s is not None else cfg.timeout_s)
        self._endpoint = endpoint
        self._client_factory = client_factory

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return "serper"

    def is_configured(self) -> bool:
        """Return True when Serper API key is configured."""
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
        """Query Serper Search API and return normalized SearchResult list."""
        del categories
        if not self._api_key:
            raise SearchError(
                "SERPER_API_KEY is not configured",
                provider=self.name,
                retryable=False,
            )

        body: dict[str, Any] = {
            "q": apply_domain_filter(query, domains),
            "num": max(1, min(num_results, 20)),
        }
        if lang:
            body["hl"] = lang.split("-", maxsplit=1)[0].lower()
        if recency and (tbs := _TBS_MAP.get(recency.strip().lower())):
            body["tbs"] = tbs

        headers = {
            "X-API-KEY": self._api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        client = self._client_factory() if self._client_factory else None
        try:
            _, _, payload = await perform_json_request(
                provider=self.name,
                method="POST",
                url=self._endpoint,
                timeout_s=self._timeout_s,
                headers=headers,
                json_body=body,
                client=client,
            )
        finally:
            if client is not None:
                await client.aclose()

        raw_items = payload.get("organic", []) if isinstance(payload, dict) else []
        results: list[SearchResult] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            url = str(item.get("link") or item.get("url") or "").strip()
            if not url:
                continue
            results.append(
                SearchResult(
                    title=str(item.get("title") or url).strip(),
                    url=url,
                    snippet=str(item.get("snippet") or "").strip(),
                    date=normalize_date(item.get("date")),
                    engine=self.name,
                )
            )
            if len(results) >= num_results:
                break
        return results


__all__ = ["SERPER_ENDPOINT", "SerperSearchProvider"]
