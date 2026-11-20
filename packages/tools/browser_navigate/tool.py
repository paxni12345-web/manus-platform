"""Browser navigation tool with SSRF validation and untrusted content wrapping.

Callers: Agent tool runner and built-in tool catalog (`packages/tools/catalog.py`).
Constraints: Validates initial/redirect URLs via `ssrf_guard` and wraps page content.
"""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import BrowserFrame
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.ssrf_guard import (
    ResolverFn,
    validate_redirect_target,
    validate_url,
)
from packages.security.untrusted_wrapper import escape_untrusted_tags, wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import PolicyDenied, ToolTimeout
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_NAME, TOOL_SPEC, TOOL_TIMEOUT_S, BrowserNavigateArgs


class BrowserNavigateTool(Tool):
    """Navigate the sandbox browser to an SSRF-validated public URL."""

    args_model = BrowserNavigateArgs
    args_schema = BrowserNavigateArgs

    def __init__(self, *, resolver: ResolverFn | None = None) -> None:
        self._resolver = resolver

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    def _validate_target(self, url: str, *, current_url: str | None = None) -> str:
        try:
            endpoint = (
                validate_redirect_target(current_url, url, resolver=self._resolver)
                if current_url is not None
                else validate_url(url, resolver=self._resolver)
            )
        except AppError as exc:
            raise PolicyDenied(
                exc.message,
                policy="ssrf_guard",
                code=exc.code,
                hint=exc.hint,
                details=exc.details,
            ) from exc
        return endpoint.url

    async def run(
        self,
        args: BrowserNavigateArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserNavigateArgs)
            else cast(BrowserNavigateArgs, self.validate_args(args))
        )

        safe_url = self._validate_target(parsed.url)
        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "navigate",
            {
                "action": "navigate",
                "url": safe_url,
                "wait_until": parsed.wait_until,
            },
        )

        if bool(raw.get("timed_out")):
            raise ToolTimeout(
                f"Browser navigation to {safe_url!r} timed out",
                tool_name=TOOL_NAME,
                timeout_s=TOOL_TIMEOUT_S,
            )

        current_hop = safe_url
        redirect_hops = raw.get("redirect_chain") or raw.get("redirects")
        if isinstance(redirect_hops, list):
            for hop in redirect_hops:
                if isinstance(hop, str) and hop:
                    current_hop = self._validate_target(hop, current_url=current_hop)

        final_url = str(raw.get("url") or current_hop)
        if final_url != current_hop:
            final_url = self._validate_target(final_url, current_url=current_hop)

        if raw.get("ok") is False:
            message = escape_untrusted_tags(
                str(raw.get("error") or f"Failed to navigate to {final_url}")
            )
            return ToolResult(
                ok=False,
                output={
                    "url": final_url,
                    "content": wrap_untrusted(message, source=final_url),
                },
                error=ToolError(
                    code=ErrorCode.SANDBOX_UNAVAILABLE,
                    message=message,
                    retryable=True,
                ),
            )

        title = str(raw.get("title") or "")
        raw_elements = raw.get("elements")
        elements: list[dict[str, Any]] = []
        if isinstance(raw_elements, list):
            for idx, item in enumerate(raw_elements):
                if isinstance(item, dict):
                    entry = dict(item)
                    entry["index"] = int(entry.get("index", idx))
                    elements.append(entry)

        ctx.extra["browser_snapshot"] = {
            "url": final_url,
            "title": title,
            "elements": elements,
            "stale": False,
        }

        shot = raw.get("screenshot_b64")
        if isinstance(shot, str) and shot and ctx.event_emitter is not None:
            frame = BrowserFrame(
                image_ref=f"data:image/jpeg;base64,{shot}",
                url=final_url,
                title=title,
            )
            await ctx.event_emitter.emit(
                ctx.resolved_task_id,
                EventType.browser_frame,
                frame.model_dump(mode="json"),
            )

        safe_title = escape_untrusted_tags(title)
        summary = (
            f"Title: {safe_title}\nURL: {final_url}\n"
            f"Interactive elements: {len(elements)}"
        )
        wrapped = wrap_untrusted(summary, source=final_url)

        return ToolResult(
            ok=True,
            output={
                "url": final_url,
                "title": safe_title,
                "wait_until": parsed.wait_until,
                "status": int(raw.get("status", 200)),
                "element_count": len(elements),
                "content": wrapped,
            },
        )


TOOL = BrowserNavigateTool()


def build_tool() -> BrowserNavigateTool:
    """Construct the default BrowserNavigateTool instance."""
    return BrowserNavigateTool()


__all__ = ["TOOL", "BrowserNavigateTool", "build_tool"]
