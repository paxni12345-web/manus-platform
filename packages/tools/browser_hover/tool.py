"""Browser hover tool implementation."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.tool import ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserHoverArgs


class BrowserHoverTool(Tool):
    """Hover over a DOM element by snapshot index."""

    args_model = BrowserHoverArgs
    args_schema = BrowserHoverArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self, args: BrowserHoverArgs | dict[str, Any], ctx: ToolContext
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserHoverArgs)
            else cast(BrowserHoverArgs, self.validate_args(args))
        )
        sandbox = SandboxBinding.from_context(ctx)
        await sandbox.browser("hover", {"index": parsed.index})
        return ToolResult(
            ok=True,
            output=f"Hovered over element {parsed.index}",
        )


def build_tool() -> BrowserHoverTool:
    """Instantiate BrowserHoverTool."""
    return BrowserHoverTool()


TOOL = build_tool()
