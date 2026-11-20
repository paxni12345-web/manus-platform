"""web_search tool orchestrating admin SearXNG -> Brave/Tavily/Serper -> DDG.

Callers: ToolCatalog/ToolExecutor, agent_core tool_dispatcher, and unit tests.
Constraints: Read-only risk=low; SEARXNG_URL stays admin-only; wraps output untrusted.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from typing import Final
from urllib.parse import parse_qs, unquote, urlsplit

import httpx
from bs4 import BeautifulSoup, Tag

from packages.config.settings import SearchSettings
from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.observability.logging import get_logger
from packages.security.untrusted_wrapper import wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.web.search_providers.base import (
    SearchError,
    SearchProvider,
    SearchResult,
    apply_domain_filter,
    normalize_hits,
    perform_request,
)
from packages.tools.web.search_providers.brave import BraveSearchProvider
from packages.tools.web.search_providers.searxng import SearxngSearchProvider
from packages.tools.web.search_providers.serper import SerperSearchProvider
from packages.tools.web.search_providers.tavily import TavilySearchProvider
from packages.tools.web_search.schema import TOOL_SPEC, WebSearchArgs

logger = get_logger("manus.tools.web_search")

DDG_HTML_ENDPOINT: Final[str] = "https://html.duckduckgo.com/html/"
_MAX_SNIPPET_CHARS: Final[int] = 600


def _unwrap_ddg_href(raw_href: str) -> str:
    href = raw_href.strip()
    if href.startswith("//"):
        href = f"https:{href}"
    parsed = urlsplit(href)
    if "duckduckgo.com" in (parsed.hostname or "") and parsed.path.startswith("/l/"):
        uddg = parse_qs(parsed.query).get("uddg")
        if uddg and uddg[0]:
            return unquote(uddg[0])
    return href


class _DuckDuckGoFallbackProvider:
    """Built-in optional DuckDuckGo HTML fallback when upstream providers fail."""

    def __init__(
        self,
        *,
        timeout_s: float = 10.0,
        endpoint: str = DDG_HTML_ENDPOINT,
        client_factory: Callable[[], httpx.AsyncClient] | None = None,
    ) -> None:
        self._timeout_s = timeout_s
        self._endpoint = endpoint
        self._client_factory = client_factory

    @property
    def name(self) -> str:
        return "ddg"

    def is_configured(self) -> bool:
        return True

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
        del lang, categories, recency
        resp = await perform_request(
            provider=self.name,
            method="GET",
            url=self._endpoint,
            timeout_s=self._timeout_s,
            params={"q": apply_domain_filter(query, domains)},
            headers={"Accept": "text/html", "User-Agent": "ManusBot/1.0"},
            client=self._client_factory() if self._client_factory else None,
        )
        out: list[SearchResult] = []
        for a_tag in BeautifulSoup(resp.text, "lxml").select("a.result__a"):
            href = a_tag.get("href") if isinstance(a_tag, Tag) else None
            if not isinstance(href, str) or not href.strip():
                continue
            target_url = _unwrap_ddg_href(href)
            if not target_url.startswith(("http://", "https://")):
                continue
            parent = a_tag.parent.parent if a_tag.parent else None
            snip_el = parent.select_one(".result__snippet") if parent else None
            out.append(
                SearchResult(
                    title=a_tag.get_text(" ", strip=True) or target_url,
                    url=target_url,
                    snippet=snip_el.get_text(" ", strip=True) if snip_el else "",
                    date=None,
                    engine=self.name,
                )
            )
            if len(out) >= num_results:
                break
        return out


def _err_result(message: str, *, hint: str, retryable: bool = False) -> ToolResult:
    return ToolResult(
        ok=False,
        error=ToolError(
            code=ErrorCode.SANDBOX_UNAVAILABLE,
            message=message,
            hint=hint,
            retryable=retryable,
        ),
    )


class WebSearchTool(Tool):
    """Public web search tool with SearXNG primary + ordered fallback providers."""

    args_schema = WebSearchArgs

    def __init__(
        self,
        *,
        providers: Sequence[SearchProvider] | None = None,
        settings: SearchSettings | None = None,
        client_factory: Callable[[], httpx.AsyncClient] | None = None,
        enable_ddg_fallback: bool | None = None,
    ) -> None:
        self._providers = tuple(providers) if providers is not None else None
        self._settings = settings
        self._client_factory = client_factory
        self._enable_ddg_fallback = enable_ddg_fallback

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for web_search."""
        return TOOL_SPEC

    def _build_chain(self, ctx: ToolContext) -> list[SearchProvider]:
        if self._providers is not None:
            return [p for p in self._providers if p.is_configured()]
        cfg = self._settings or (
            ctx.settings.search if ctx.settings is not None else SearchSettings()
        )
        cf = self._client_factory
        chain: list[SearchProvider] = [
            SearxngSearchProvider(settings=cfg, client_factory=cf),
            BraveSearchProvider(settings=cfg, client_factory=cf),
            TavilySearchProvider(settings=cfg, client_factory=cf),
            SerperSearchProvider(settings=cfg, client_factory=cf),
        ]
        active = [p for p in chain if p.is_configured()]
        use_ddg = (
            cfg.enable_ddg_fallback
            if self._enable_ddg_fallback is None
            else self._enable_ddg_fallback
        )
        if use_ddg:
            active.append(
                _DuckDuckGoFallbackProvider(timeout_s=cfg.timeout_s, client_factory=cf)
            )
        return active

    async def run(self, args: WebSearchArgs, ctx: ToolContext) -> ToolResult:
        """Execute search across configured providers and wrap untrusted results."""
        parsed = args if isinstance(args, WebSearchArgs) else self.validate_args(args)
        chain = self._build_chain(ctx)
        if not chain:
            return _err_result(
                "No search providers are configured or enabled.",
                hint="Configure SEARXNG_URL or fallback API keys in admin settings.",
            )

        failures: list[tuple[str, SearchError]] = []
        limit = min(parsed.num_results, 10)
        for provider in chain:
            try:
                hits = await provider.search(
                    parsed.query,
                    num_results=limit,
                    recency=parsed.recency,
                    domains=parsed.domains,
                )
            except SearchError as exc:
                logger.warning(
                    "web_search_provider_failed",
                    provider=provider.name,
                    reason=exc.message,
                )
                failures.append((provider.name, exc))
                continue

            items = normalize_hits(
                hits,
                num_results=limit,
                domains=parsed.domains,
                max_snippet=_MAX_SNIPPET_CHARS,
            )
            payload = json.dumps(
                {
                    "provider": provider.name,
                    "query": parsed.query,
                    "count": len(items),
                    "results": items,
                },
                ensure_ascii=False,
                indent=2,
            )
            return ToolResult(
                ok=True,
                output=wrap_untrusted(payload, source=f"web_search:{provider.name}"),
            )

        fmt_err = next((e for _, e in failures if "format=json" in e.message), None)
        if fmt_err is not None:
            return ToolResult(ok=False, error=fmt_err.to_tool_error())
        summary = "; ".join(f"{name}: {err.message}" for name, err in failures)
        return _err_result(
            f"All search providers failed: {summary}",
            hint="Check SEARXNG_URL connectivity or fallback search keys.",
            retryable=any(err.retryable for _, err in failures),
        )


def build_tool() -> WebSearchTool:
    """Instantiate default WebSearchTool for catalog auto-discovery."""
    return WebSearchTool()


__all__ = ["DDG_HTML_ENDPOINT", "WebSearchTool", "build_tool"]
