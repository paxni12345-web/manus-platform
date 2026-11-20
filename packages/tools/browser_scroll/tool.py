"""Browser scroll tool for scrolling the viewport or a scrollable element container.

Callers: Agent tool runner and built-in tool catalog (`packages/tools/catalog.py`).
Constraints: Reports scroll position and boundary flags while wrapping output.
"""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.tool import ToolResult, ToolSpec
from packages.security.untrusted_wrapper import escape_untrusted_tags, wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserScrollArgs


class BrowserScrollTool(Tool):
    """Scroll the browser viewport or a target element in any of the four directions."""

    args_model = BrowserScrollArgs
    args_schema = BrowserScrollArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: BrowserScrollArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserScrollArgs)
            else cast(BrowserScrollArgs, self.validate_args(args))
        )

        delta_y = (
            parsed.amount
            if parsed.direction == "down"
            else (-parsed.amount if parsed.direction == "up" else 0)
        )
        delta_x = (
            parsed.amount
            if parsed.direction == "right"
            else (-parsed.amount if parsed.direction == "left" else 0)
        )

        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "scroll",
            {
                "action": "scroll",
                "direction": parsed.direction,
                "amount": parsed.amount,
                "delta_x": delta_x,
                "delta_y": delta_y,
                "index": parsed.index,
            },
        )

        url = str(raw.get("url") or "about:blank")
        title = str(raw.get("title") or "")
        safe_title = escape_untrusted_tags(title)

        scroll_x = int(raw.get("scroll_x", max(0, delta_x)))
        scroll_y = int(raw.get("scroll_y", max(0, delta_y)))
        scroll_height = int(raw.get("scroll_height", 0))
        viewport_height = int(raw.get("viewport_height", 0))

        if "at_bottom" in raw:
            at_bottom = bool(raw["at_bottom"])
        elif scroll_height > 0 and viewport_height > 0:
            at_bottom = (scroll_y + viewport_height) >= scroll_height
        else:
            at_bottom = False

        if "at_top" in raw:
            at_top = bool(raw["at_top"])
        else:
            at_top = scroll_y <= 0 and parsed.direction == "up"

        summary = (
            f"Scrolled {parsed.direction} by {parsed.amount}px "
            f"(scroll_x={scroll_x}, scroll_y={scroll_y}, at_bottom={at_bottom})."
        )
        wrapped = wrap_untrusted(summary, source=url)

        return ToolResult(
            ok=True,
            output={
                "url": url,
                "title": safe_title,
                "direction": parsed.direction,
                "amount": parsed.amount,
                "delta_x": delta_x,
                "delta_y": delta_y,
                "index": parsed.index,
                "scroll_x": scroll_x,
                "scroll_y": scroll_y,
                "at_bottom": at_bottom,
                "at_top": at_top,
                "content": wrapped,
            },
        )


TOOL = BrowserScrollTool()


def build_tool() -> BrowserScrollTool:
    """Construct the default BrowserScrollTool instance."""
    return BrowserScrollTool()


__all__ = ["TOOL", "BrowserScrollTool", "build_tool"]
