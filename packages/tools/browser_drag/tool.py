"""Browser drag tool implementation."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.tool import ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolArgumentError
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserDragArgs


class BrowserDragTool(Tool):
    """Drag-and-drop between two DOM element indices."""

    args_model = BrowserDragArgs
    args_schema = BrowserDragArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self, args: BrowserDragArgs | dict[str, Any], ctx: ToolContext
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserDragArgs)
            else cast(BrowserDragArgs, self.validate_args(args))
        )
        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "drag", {"from_index": parsed.from_index, "to_index": parsed.to_index}
        )
        if raw.get("failed"):
            raise ToolArgumentError(str(raw.get("error") or "Drag-and-drop failed"))
        return ToolResult(
            ok=True,
            output=f"Dragged element {parsed.from_index} to {parsed.to_index}",
        )


def build_tool() -> BrowserDragTool:
    """Instantiate BrowserDragTool."""
    return BrowserDragTool()


TOOL = build_tool()
