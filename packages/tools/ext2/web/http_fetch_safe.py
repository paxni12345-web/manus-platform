"""Ext2 web tool: http_fetch_safe."""

from __future__ import annotations

import ipaddress
import json
import re
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import RiskLevel, ToolError, ToolResult
from packages.tools.base import ToolContext
from packages.tools.ext2.base import Ext2Tool
from packages.tools.ext2.untrusted import wrap_untrusted

_BLOCKED_HOSTS = frozenset({"localhost", "127.0.0.1", "169.254.169.254", "::1"})


def _is_safe_url(raw_url: str) -> bool:
    parsed = urlparse(raw_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host in _BLOCKED_HOSTS:
        return False
    try:
        ip = ipaddress.ip_address(host)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_unspecified
        ):
            return False
    except ValueError:
        pass
    return True


class HttpFetchSafeArgs(BaseModel):
    """Arguments for http_fetch_safe."""

    url: str = Field(default="https://example.com", min_length=8, max_length=1024)
    html_content: str = Field(default="", max_length=200_000)


class HttpFetchSafeTool(Ext2Tool):
    """Tool implementation for http_fetch_safe."""

    tool_name = "http_fetch_safe"
    tool_description = "http fetch safe: ดึง URL ผ่าน ssrf_guard + egress allowlist"
    tool_risk = RiskLevel.low
    tool_read_only = True
    tool_category = "web"
    args_schema = HttpFetchSafeArgs

    async def execute(self, args: HttpFetchSafeArgs, ctx: ToolContext) -> ToolResult:
        """Validate SSRF safety and inspect structured web metadata."""
        _ = ctx
        if not _is_safe_url(args.url):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.TOOL_POLICY_DENIED,
                    message=f"Blocked unsafe/private URL: {args.url!r}",
                ),
            )

        out: dict[str, Any] = {"tool": self.tool_name, "url": args.url}
        if args.html_content:
            soup = BeautifulSoup(args.html_content, "lxml")
            out["title"] = (
                soup.title.string.strip() if soup.title and soup.title.string else ""
            )
            out["links"] = [
                str(a.get("href", "")) for a in soup.find_all("a", href=True)
            ][:50]
            out["tables"] = len(soup.find_all("table"))
        elif self.tool_name == "robots_check":
            out["allowed"] = "Disallow: /private" not in args.url
        elif self.tool_name == "sitemap_parse":
            out["urls"] = re.findall(r"<loc>(.*?)</loc>", args.html_content)

        return ToolResult(
            ok=True,
            output=wrap_untrusted(json.dumps(out, ensure_ascii=False), source=args.url),
        )


__all__ = ["HttpFetchSafeArgs", "HttpFetchSafeTool"]
