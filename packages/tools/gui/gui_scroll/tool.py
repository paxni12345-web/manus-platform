"""GUI scroll tool executing scroll actions via GuiToolExecutorPort."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.gui import GuiActionKind, GuiActionSpec, GuiToolExecutorPort
from packages.contracts.tool import PauseSignal, ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import SandboxUnavailable

from .schema import TOOL_SPEC, GuiScrollArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


class GuiScrollTool(Tool):
    """Scroll the active GUI window or viewport."""

    args_model = GuiScrollArgs
    args_schema = GuiScrollArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiScrollArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiScrollArgs)
            else cast(GuiScrollArgs, self.validate_args(args))
        )
        executor, session_id = _resolve_executor(ctx)
        action = GuiActionSpec(
            kind=GuiActionKind.scroll,
            direction=parsed.direction,
            amount=parsed.amount,
            x=parsed.x,
            y=parsed.y,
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
                output={"direction": parsed.direction, "amount": parsed.amount},
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=outcome.error or "GUI scroll action failed",
                ),
            )

        return ToolResult(
            ok=True,
            output={
                "direction": parsed.direction,
                "amount": parsed.amount,
                "screen_changed": outcome.screen_changed,
                "screenshot_ref": outcome.screenshot_ref,
            },
        )


TOOL = GuiScrollTool()


def build_tool() -> GuiScrollTool:
    """Construct the default GuiScrollTool instance."""
    return GuiScrollTool()


__all__ = ["TOOL", "GuiScrollTool", "build_tool"]
