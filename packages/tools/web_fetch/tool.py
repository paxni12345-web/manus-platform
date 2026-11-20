"""web_fetch tool with SSRF guard, redirect checks, HTML cleaning, and untrusted wrap.

Callers: ToolCatalog/ToolExecutor, agent_core tool_dispatcher, and unit tests.
Constraints: Validates every hop via ssrf_guard; wraps output after truncation.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, Final

import httpx

from packages.config.limits import MAX_TOOL_OUTPUT_BYTES
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.ssrf_guard import (
    ResolverFn,
    validate_redirect_target,
    validate_url,
)
from packages.security.untrusted_wrapper import wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import PolicyDenied, ToolTimeout
from packages.tools.output_truncation import truncate_tool_output
from packages.tools.sandbox_binding import SandboxBinding
from packages.tools.web.html_cleaner import clean_html
from packages.tools.web_fetch.schema import TOOL_SPEC, WebFetchArgs

MAX_FETCH_BYTES: Final[int] = 2 * 1024 * 1024
MAX_REDIRECT_HOPS: Final[int] = 5
DEFAULT_FETCH_TIMEOUT_S: Final[float] = 20.0
_REDIRECT_STATUSES: Final[frozenset[int]] = frozenset({301, 302, 303, 307, 308})


def _ssrf_guard(
    url: str, *, location: str | None = None, resolver: ResolverFn | None = None
) -> str:
    try:
        if location is not None:
            return validate_redirect_target(url, location, resolver=resolver).url
        return validate_url(url, resolver=resolver).url
    except AppError as exc:
        raise PolicyDenied(
            exc.message,
            policy="ssrf_guard",
            code=exc.code,
            hint=exc.hint,
            details=exc.details,
        ) from exc


def _is_supported_content_type(content_type: str) -> bool:
    mime = content_type.split(";", maxsplit=1)[0].strip().lower()
    return not mime or mime.startswith("text/") or mime.endswith(("json", "xml"))


def _fail(
    code: ErrorCode, msg: str, *, retryable: bool = False, hint: str | None = None
) -> ToolResult:
    return ToolResult(
        ok=False,
        error=ToolError(code=code, message=msg, retryable=retryable, hint=hint),
    )


def _render_html_doc(raw_html: str, url: str) -> str:
    cleaned = clean_html(raw_html, base_url=url)
    header = f"# {cleaned.title}\n\n" if cleaned.title else ""
    return f"{header}Source: {url}\n\n{cleaned.markdown}".strip()


def _format_browser_snapshot(url: str, nav: dict[str, Any]) -> str:
    if isinstance(raw_html := nav.get("html"), str) and raw_html.strip():
        return _render_html_doc(raw_html, url)
    parts = [f"# {t}"] if (t := str(nav.get("title") or "").strip()) else []
    parts.append(f"Source: {url}")
    if isinstance(text_body := nav.get("text"), str) and text_body.strip():
        parts.append(text_body.strip())
    elif isinstance(els := nav.get("elements"), list):
        items = [
            f"- [{e.get('tag', 'node')}] {e.get('text', '')}".strip()
            for e in els
            if isinstance(e, dict) and str(e.get("text") or "").strip()
        ]
        parts.extend(["\n".join(items)] if items else [])
    return "\n\n".join(parts).strip()


class WebFetchTool(Tool):
    """Fetch public HTTP(S) web pages safely with SSRF guard and Markdown extraction."""

    args_schema = WebFetchArgs

    def __init__(
        self,
        *,
        resolver: ResolverFn | None = None,
        client_factory: Callable[[], httpx.AsyncClient] | None = None,
        max_fetch_bytes: int = MAX_FETCH_BYTES,
        max_redirects: int = MAX_REDIRECT_HOPS,
        timeout_s: float = DEFAULT_FETCH_TIMEOUT_S,
    ) -> None:
        self._resolver = resolver
        self._client_factory = client_factory
        self._max_fetch_bytes = max(1024, max_fetch_bytes)
        self._max_redirects = max(0, max_redirects)
        self._timeout_s = max(1.0, float(timeout_s))

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for web_fetch."""
        return TOOL_SPEC

    async def _read_body_capped(self, resp: httpx.Response) -> bytes:
        declared = resp.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > self._max_fetch_bytes:
            msg = f"Content-Length ({declared} B) > cap ({self._max_fetch_bytes} B)"
            raise PolicyDenied(msg, policy="resource_cap")
        chunks: list[bytes] = []
        total = 0
        async for chunk in resp.aiter_bytes():
            total += len(chunk)
            if total > self._max_fetch_bytes:
                msg = f"Fetched response exceeded {self._max_fetch_bytes} byte limit"
                raise PolicyDenied(msg, policy="resource_cap")
            chunks.append(chunk)
        return b"".join(chunks)

    async def _fetch_http(
        self, start_url: str
    ) -> tuple[str, str, str, bytes] | ToolResult:
        current_url = start_url
        headers = {
            "Accept": "text/html,text/plain,application/json,*/*;q=0.5",
            "User-Agent": "ManusFetch/1.0",
        }
        cf = self._client_factory
        client = (
            cf()
            if cf
            else httpx.AsyncClient(timeout=self._timeout_s, follow_redirects=False)
        )
        try:
            for hop in range(self._max_redirects + 1):
                async with client.stream(
                    "GET", current_url, headers=headers, follow_redirects=False
                ) as resp:
                    if resp.status_code in _REDIRECT_STATUSES:
                        loc = resp.headers.get("location", "").strip()
                        if not loc:
                            msg = "Redirect missing Location header"
                            raise PolicyDenied(msg, policy="ssrf_guard")
                        if hop >= self._max_redirects:
                            break
                        current_url = _ssrf_guard(
                            current_url, location=loc, resolver=self._resolver
                        )
                        continue
                    if resp.status_code >= 400:
                        return _fail(
                            ErrorCode.SANDBOX_UNAVAILABLE,
                            f"Target URL returned HTTP {resp.status_code}",
                            retryable=resp.status_code >= 500,
                        )
                    ctype = resp.headers.get("content-type", "")
                    if not _is_supported_content_type(ctype):
                        return _fail(
                            ErrorCode.VALIDATION_ERROR,
                            f"Unsupported binary content-type {ctype!r}",
                            hint="web_fetch extracts text, HTML, JSON, or XML only.",
                        )
                    data = await self._read_body_capped(resp)
                    return current_url, ctype, resp.encoding or "utf-8", data
        except httpx.TimeoutException as exc:
            raise ToolTimeout(
                f"web_fetch timed out after {self._timeout_s:g}s",
                tool_name="web_fetch",
                timeout_s=self._timeout_s,
            ) from exc
        except httpx.HTTPError as exc:
            return _fail(
                ErrorCode.SANDBOX_UNAVAILABLE,
                f"HTTP fetch failed: {exc}",
                retryable=True,
            )
        finally:
            await client.aclose()
        msg = f"Exceeded maximum redirect hops ({self._max_redirects})"
        raise PolicyDenied(msg, policy="ssrf_guard")

    async def run(self, args: WebFetchArgs, ctx: ToolContext) -> ToolResult:
        """Validate URL for SSRF, fetch page content, clean HTML, and wrap output."""
        parsed = args if isinstance(args, WebFetchArgs) else self.validate_args(args)
        _ssrf_guard(parsed.url, resolver=self._resolver)

        if parsed.render_js:
            sandbox = SandboxBinding.from_context(ctx)
            nav = await sandbox.browser("navigate", {"url": parsed.url})
            final_url = str(nav.get("url") or parsed.url)
            if final_url != parsed.url and final_url.startswith(
                ("http://", "https://")
            ):
                _ssrf_guard(final_url, resolver=self._resolver)
            raw_doc = _format_browser_snapshot(final_url, nav)
        else:
            res = await self._fetch_http(parsed.url)
            if isinstance(res, ToolResult):
                return res
            final_url, ctype, charset, raw_bytes = res
            text = raw_bytes.decode(charset, errors="replace")
            mime = ctype.split(";", maxsplit=1)[0].strip().lower()
            if "html" in mime or (not mime and "<html" in text.lower()):
                raw_doc = _render_html_doc(text, final_url)
            elif mime.endswith("json"):
                try:
                    pretty = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
                except ValueError:
                    pretty = text
                raw_doc = f"Source: {final_url}\n\n```json\n{pretty}\n```"
            else:
                raw_doc = f"Source: {final_url}\n\n{text.strip()}"

        cap = min(MAX_TOOL_OUTPUT_BYTES, max(512, parsed.max_chars))
        trunc = await truncate_tool_output(
            raw_doc, ctx=ctx, tool_name="web_fetch", max_bytes=cap
        )
        body = (
            str(trunc.content)
            if trunc.was_truncated
            else str(trunc.content)[: parsed.max_chars].rstrip()
        )
        return ToolResult(ok=True, output=wrap_untrusted(body, source=final_url))


def build_tool() -> WebFetchTool:
    """Instantiate default WebFetchTool for catalog auto-discovery."""
    return WebFetchTool()


__all__ = [
    "DEFAULT_FETCH_TIMEOUT_S",
    "MAX_FETCH_BYTES",
    "MAX_REDIRECT_HOPS",
    "WebFetchTool",
    "build_tool",
]
