"""Self-hosted SearXNG JSON API primary search provider (ADR-006).

Callers: packages/tools/web_search/tool.py and unit tests.
Constraints: Base URL read strictly from admin SearchSettings; never LLM args.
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

_TIME_RANGE_MAP: Final[dict[str, str]] = {
    "day": "day",
    "week": "week",
    "month": "month",
    "year": "year",
}


class SearxngSearchProvider:
    """Admin-configured SearXNG `/search?format=json` provider."""

    def __init__(
        self,
        *,
        settings: SearchSettings | None = None,
        base_url: str | None = None,
        lang: str | None = None,
        categories: str | None = None,
        secret_key: str | None = None,
        timeout_s: float | None = None,
        client_factory: Callable[[], httpx.AsyncClient] | None = None,
    ) -> None:
        cfg = settings or SearchSettings()
        raw_url = base_url if base_url is not None else cfg.searxng_url
        self._base_url = str(raw_url).strip().rstrip("/") if raw_url else None
        self._lang = lang or cfg.searxng_lang
        self._categories = categories or cfg.searxng_categories
        if secret_key is not None:
            self._secret_key: str | None = secret_key
        elif cfg.searxng_secret_key is not None:
            self._secret_key = cfg.searxng_secret_key.get_secret_value()
        else:
            self._secret_key = None
        self._timeout_s = float(timeout_s if timeout_s is not None else cfg.timeout_s)
        self._client_factory = client_factory

    @property
    def name(self) -> str:
        """Canonical provider identifier."""
        return "searxng"

    def is_configured(self) -> bool:
        """Return True when admin SEARXNG_URL is configured."""
        return bool(self._base_url)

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
        """Query admin SearXNG JSON API and return normalized SearchResult list."""
        if not self._base_url:
            raise SearchError(
                "SEARXNG_URL is not configured in admin SearchSettings",
                provider=self.name,
                retryable=False,
            )

        effective_q = apply_domain_filter(query, domains)
        params: dict[str, Any] = {
            "q": effective_q,
            "format": "json",
            "language": lang or self._lang,
            "categories": categories or self._categories,
        }
        if recency and (tr := _TIME_RANGE_MAP.get(recency.strip().lower())):
            params["time_range"] = tr

        headers: dict[str, str] = {"Accept": "application/json"}
        if self._secret_key:
            headers["Authorization"] = f"Bearer {self._secret_key}"

        client = self._client_factory() if self._client_factory else None
        try:
            try:
                _, _, payload = await perform_json_request(
                    provider=self.name,
                    method="GET",
                    url=f"{self._base_url}/search",
                    timeout_s=self._timeout_s,
                    params=params,
                    headers=headers,
                    client=client,
                )
            except SearchError as exc:
                if exc.status_code == 403 or "non-JSON" in exc.message:
                    raise SearchError(
                        "SearXNG JSON output failed (format=json appears disabled "
                        "on this instance; enable formats: [html, json] in "
                        "infra/searxng/settings.yml)",
                        provider=self.name,
                        status_code=exc.status_code,
                        code=exc.code,
                        hint="Verify search.formats includes json in SearXNG settings.",
                        retryable=False,
                    ) from exc
                raise
        finally:
            if client is not None:
                await client.aclose()

        if not isinstance(payload, dict) or not isinstance(
            payload.get("results"), list
        ):
            raise SearchError(
                "SearXNG response missing 'results' list (format=json may be disabled)",
                provider=self.name,
                retryable=False,
            )

        results: list[SearchResult] = []
        for item in payload["results"]:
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
                    date=normalize_date(
                        item.get("publishedDate") or item.get("pubdate")
                    ),
                    engine=str(item.get("engine") or self.name),
                )
            )
            if len(results) >= num_results:
                break
        return results


__all__ = ["SearxngSearchProvider"]
