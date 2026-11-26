"""GUI drag-and-drop tool executing drag actions via GuiToolExecutorPort."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.gui import GuiActionKind, GuiActionSpec, GuiToolExecutorPort
from packages.contracts.tool import PauseSignal, ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import SandboxUnavailable

from .schema import TOOL_SPEC, GuiDragArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


class GuiDragTool(Tool):
    """Drag and drop from one screen coordinate to another."""

    args_model = GuiDragArgs
    args_schema = GuiDragArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiDragArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiDragArgs)
            else cast(GuiDragArgs, self.validate_args(args))
        )
        executor, session_id = _resolve_executor(ctx)
        action = GuiActionSpec(
            kind=GuiActionKind.drag,
            x=parsed.from_x,
            y=parsed.from_y,
            to_x=parsed.to_x,
            to_y=parsed.to_y,
        )
        outcome = await executor.execute_gui_action(session_id, action)

        if outcome.takeover_required is not None:
            return ToolResult(
                ok=True,
                output={
                    "takeover_required": outcome.takeover_required.value,
                    "screenshot_ref": outcome.screenshot_ref,
                },
                pause_signal=PauseSignal(
                    reason="takeover_required",
                    action=outcome.takeover_required.value,
                ),
            )

        if not outcome.ok:
            return ToolResult(
                ok=False,
                output={
                    "from": {"x": parsed.from_x, "y": parsed.from_y},
                    "to": {"x": parsed.to_x, "y": parsed.to_y},
                },
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=outcome.error or "GUI drag action failed",
                ),
            )

        return ToolResult(
            ok=True,
            output={
                "from": {"x": parsed.from_x, "y": parsed.from_y},
                "to": {"x": parsed.to_x, "y": parsed.to_y},
                "screen_changed": outcome.screen_changed,
                "screenshot_ref": outcome.screenshot_ref,
            },
        )


TOOL = GuiDragTool()


def build_tool() -> GuiDragTool:
    """Construct the default GuiDragTool instance."""
    return GuiDragTool()


__all__ = ["TOOL", "GuiDragTool", "build_tool"]
