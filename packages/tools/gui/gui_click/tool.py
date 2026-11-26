"""GUI click tool executing click, double-click, or right-click actions."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.gui import GuiActionKind, GuiActionSpec, GuiToolExecutorPort
from packages.contracts.tool import PauseSignal, ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import SandboxUnavailable

from .schema import TOOL_SPEC, GuiClickArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


class GuiClickTool(Tool):
    """Click, double-click, or right-click a UI target_ref or screen coordinate."""

    args_model = GuiClickArgs
    args_schema = GuiClickArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiClickArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiClickArgs)
            else cast(GuiClickArgs, self.validate_args(args))
        )
        executor, session_id = _resolve_executor(ctx)
        if parsed.double:
            kind = GuiActionKind.double_click
        elif parsed.button == "right":
            kind = GuiActionKind.right_click
        else:
            kind = GuiActionKind.click

        action = GuiActionSpec(
            kind=kind,
            target_ref=parsed.target_ref,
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
                output={"kind": kind.value, "target_ref": parsed.target_ref},
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=outcome.error or "GUI click action failed",
                ),
            )

        return ToolResult(
            ok=True,
            output={
                "kind": kind.value,
                "target_ref": parsed.target_ref,
                "coordinates": (
                    {"x": parsed.x, "y": parsed.y}
                    if parsed.x is not None and parsed.y is not None
                    else None
                ),
                "screen_changed": outcome.screen_changed,
                "screenshot_ref": outcome.screenshot_ref,
            },
        )


TOOL = GuiClickTool()


def build_tool() -> GuiClickTool:
    """Construct the default GuiClickTool instance."""
    return GuiClickTool()


__all__ = ["TOOL", "GuiClickTool", "build_tool"]
