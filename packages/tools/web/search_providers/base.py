"""SearchProvider Protocol, normalized SearchResult model, and shared HTTP helpers.

Callers: searxng/brave/tavily/serper providers and packages/tools/web_search/tool.py.
Constraints: Zero secrets in logs; raises structured SearchError (ToolExecutionError).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol, runtime_checkable
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import JsonDict
from packages.contracts.errors import ErrorCode
from packages.tools.errors import ToolExecutionError


class SearchResult(BaseModel):
    """Normalized public web search hit returned across all search providers."""

    model_config = ConfigDict(frozen=True)

    title: str
    url: str = Field(min_length=1)
    snippet: str = ""
    date: str | None = None
    engine: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        """Return canonical {title, url, snippet, date} representation."""
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "date": self.date,
        }


class SearchError(ToolExecutionError):
    """Structured error raised when an external search provider fails."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        status_code: int | None = None,
        code: ErrorCode = ErrorCode.SANDBOX_UNAVAILABLE,
        hint: str | None = None,
        retryable: bool = True,
        details: JsonDict | None = None,
    ) -> None:
        merged = dict(details) if details is not None else {}
        merged["provider"] = provider
        if status_code is not None:
            merged["status_code"] = status_code
        super().__init__(
            code,
            message,
            hint=hint,
            details=merged,
            retryable=retryable,
        )
        self.provider = provider
        self.status_code = status_code


@runtime_checkable
class SearchProvider(Protocol):
    """Abstract async web search backend returning normalized SearchResult items."""

    @property
    def name(self) -> str: ...

    def is_configured(self) -> bool: ...

    async def search(
        self,
        query: str,
        *,
        num_results: int = 10,
        lang: str | None = None,
        categories: str | None = None,
        recency: str | None = None,
        domains: list[str] | None = None,
    ) -> list[SearchResult]: ...


def apply_domain_filter(query: str, domains: Sequence[str] | None) -> str:
    """Append `site:` constraints cleanly for engines lacking native domain params."""
    clean = [d.strip().lstrip(".") for d in (domains or ()) if d and d.strip()]
    if not clean:
        return query
    clause = " OR ".join(f"site:{d}" for d in clean)
    return f"{query} ({clause})" if len(clean) > 1 else f"{query} {clause}"


def normalize_date(value: Any) -> str | None:
    """Normalize optional publication date scalar to trimmed string or None."""
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def normalize_hits(
    results: Sequence[SearchResult],
    *,
    num_results: int,
    domains: Sequence[str] | None,
    max_snippet: int = 600,
) -> list[dict[str, str | None]]:
    """Domain-filter, trim snippets, and cap hits to {title,url,snippet,date}."""
    wanted = [d.strip().lower().lstrip(".") for d in domains or () if d.strip()]
    items: list[dict[str, str | None]] = []
    for hit in results:
        host = (urlsplit(hit.url).hostname or "").lower().rstrip(".")
        if wanted and not any(host == d or host.endswith(f".{d}") for d in wanted):
            continue
        snip = hit.snippet.strip()
        if len(snip) > max_snippet:
            snip = snip[: max_snippet - 3].rstrip() + "..."
        items.append(
            {"title": hit.title, "url": hit.url, "snippet": snip, "date": hit.date}
        )
        if len(items) >= num_results:
            break
    return items


async def perform_request(
    *,
    provider: str,
    method: str,
    url: str,
    timeout_s: float = 10.0,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    json_body: dict[str, Any] | None = None,
    client: httpx.AsyncClient | None = None,
) -> httpx.Response:
    """Execute HTTP search request, mapping transport and HTTP failures."""
    owns_client = client is None
    http = client or httpx.AsyncClient(timeout=timeout_s)
    try:
        resp = await http.request(
            method, url, params=params, headers=headers, json=json_body
        )
    except httpx.TimeoutException as exc:
        raise SearchError(
            f"{provider} request timed out after {timeout_s:g}s",
            provider=provider,
            code=ErrorCode.TOOL_TIMEOUT,
            retryable=True,
        ) from exc
    except httpx.HTTPError as exc:
        raise SearchError(
            f"{provider} HTTP transport error: {exc}",
            provider=provider,
            retryable=True,
        ) from exc
    finally:
        if owns_client:
            await http.aclose()

    if resp.status_code == 429:
        raise SearchError(
            f"{provider} rate limit exceeded (HTTP 429)",
            provider=provider,
            status_code=429,
            code=ErrorCode.RATE_LIMITED,
            retryable=True,
        )
    if resp.status_code >= 400:
        raise SearchError(
            f"{provider} returned HTTP {resp.status_code}",
            provider=provider,
            status_code=resp.status_code,
            retryable=resp.status_code >= 500,
        )
    return resp


async def perform_json_request(*, provider: str, **kwargs: Any) -> tuple[int, str, Any]:
    """Execute HTTP search request and decode JSON payload."""
    resp = await perform_request(provider=provider, **kwargs)
    ctype = resp.headers.get("content-type", "").lower()
    try:
        payload = resp.json()
    except ValueError as exc:
        raise SearchError(
            f"{provider} returned invalid non-JSON payload (content-type={ctype!r})",
            provider=provider,
            status_code=resp.status_code,
            retryable=False,
        ) from exc
    return resp.status_code, ctype, payload


__all__ = [
    "SearchError",
    "SearchProvider",
    "SearchResult",
    "apply_domain_filter",
    "normalize_date",
    "normalize_hits",
    "perform_json_request",
    "perform_request",
]
