"""GUI find-element tool grounding UI elements via GuiToolExecutorPort."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.gui import GuiToolExecutorPort
from packages.contracts.tool import ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import SandboxUnavailable

from .schema import TOOL_SPEC, GuiFindElementArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


class GuiFindElementTool(Tool):
    """Locate a UI element reference using a11y, OCR, or vision grounding."""

    args_model = GuiFindElementArgs
    args_schema = GuiFindElementArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiFindElementArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiFindElementArgs)
            else cast(GuiFindElementArgs, self.validate_args(args))
        )
        executor, session_id = _resolve_executor(ctx)
        ref = await executor.find_element(session_id, parsed.description)
        return ToolResult(
            ok=True,
            output={
                "found": ref is not None,
                "target_ref": ref,
                "description": parsed.description,
            },
        )


TOOL = GuiFindElementTool()


def build_tool() -> GuiFindElementTool:
    """Construct the default GuiFindElementTool instance."""
    return GuiFindElementTool()


__all__ = ["TOOL", "GuiFindElementTool", "build_tool"]
