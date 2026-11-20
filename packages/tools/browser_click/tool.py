"""Browser click tool for interacting with DOM elements by index or coordinates.

Callers: Agent tool runner and built-in tool catalog (`packages/tools/catalog.py`).
Constraints: Validates index against active snapshot and wraps output as untrusted.
"""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolResult, ToolSpec
from packages.security.untrusted_wrapper import escape_untrusted_tags, wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolArgumentError
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserClickArgs


class BrowserClickTool(Tool):
    """Click an interactive element by snapshot index or viewport (x, y) coordinates."""

    args_model = BrowserClickArgs
    args_schema = BrowserClickArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: BrowserClickArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserClickArgs)
            else cast(BrowserClickArgs, self.validate_args(args))
        )

        snapshot = ctx.extra.get("browser_snapshot")
        selector: str | None = None
        prev_url = ""
        if isinstance(snapshot, dict):
            prev_url = str(snapshot.get("url") or "")
            if parsed.index is not None:
                if bool(snapshot.get("stale")):
                    msg = (
                        "Browser DOM snapshot is stale; "
                        "run browser_view before clicking by index."
                    )
                    raise ToolArgumentError(
                        msg,
                        field="index",
                        code=ErrorCode.INVALID_TRANSITION,
                    )
                snap_elements = snapshot.get("elements")
                if isinstance(snap_elements, list):
                    if parsed.index >= len(snap_elements):
                        msg = (
                            f"Element index {parsed.index} is out of range "
                            f"(available: {len(snap_elements)}); run browser_view."
                        )
                        raise ToolArgumentError(msg, field="index")
                    target = snap_elements[parsed.index]
                    if isinstance(target, dict) and target.get("selector"):
                        selector = str(target["selector"])

        sandbox = SandboxBinding.from_context(ctx)
        payload: dict[str, Any] = {
            "action": "click",
            "index": parsed.index,
            "selector": selector,
            "x": parsed.x,
            "y": parsed.y,
            "button": parsed.button,
            "double": parsed.double,
        }
        raw = await sandbox.browser("click", payload)

        if raw.get("stale_snapshot"):
            raise ToolArgumentError(
                "Browser DOM snapshot is stale; run browser_view before clicking.",
                field="index",
                code=ErrorCode.INVALID_TRANSITION,
            )
        if raw.get("out_of_range"):
            raise ToolArgumentError(
                f"Element index {parsed.index} is out of range.",
                field="index",
            )

        url = str(raw.get("url") or prev_url or "about:blank")
        title = str(raw.get("title") or "")
        safe_title = escape_untrusted_tags(title)
        navigated = bool(raw.get("navigated")) or (bool(prev_url) and url != prev_url)

        raw_elements = raw.get("elements")
        if isinstance(raw_elements, list) and (not navigated or len(raw_elements) > 0):
            ctx.extra["browser_snapshot"] = {
                "url": url,
                "title": title,
                "elements": [dict(el) for el in raw_elements if isinstance(el, dict)],
                "stale": False,
            }
        elif navigated and isinstance(snapshot, dict):
            ctx.extra["browser_snapshot"] = {
                "url": url,
                "title": title,
                "elements": [],
                "stale": True,
            }

        target_desc = (
            f"index={parsed.index}"
            if parsed.index is not None
            else f"coords=({parsed.x}, {parsed.y})"
        )
        summary = (
            f"Clicked {target_desc} (button={parsed.button}, double={parsed.double}). "
            f"URL: {url} Title: {safe_title}"
        )
        wrapped = wrap_untrusted(summary, source=url)

        return ToolResult(
            ok=True,
            output={
                "url": url,
                "title": safe_title,
                "clicked_index": parsed.index,
                "coordinates": (
                    {"x": parsed.x, "y": parsed.y}
                    if parsed.x is not None and parsed.y is not None
                    else None
                ),
                "button": parsed.button,
                "double": parsed.double,
                "navigated": navigated,
                "content": wrapped,
            },
        )


TOOL = BrowserClickTool()


def build_tool() -> BrowserClickTool:
    """Construct the default BrowserClickTool instance."""
    return BrowserClickTool()


__all__ = ["TOOL", "BrowserClickTool", "build_tool"]
