"""GUI type tool for entering text or pressing shortcut keys via GuiToolExecutorPort."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.gui import GuiActionKind, GuiActionSpec, GuiToolExecutorPort
from packages.contracts.tool import PauseSignal, ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import SandboxUnavailable

from .schema import TOOL_SPEC, GuiTypeArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


class GuiTypeTool(Tool):
    """Type Unicode/Thai text or send key chords to the active GUI session."""

    args_model = GuiTypeArgs
    args_schema = GuiTypeArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiTypeArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiTypeArgs)
            else cast(GuiTypeArgs, self.validate_args(args))
        )
        executor, session_id = _resolve_executor(ctx)
        kind = GuiActionKind.type if parsed.text is not None else GuiActionKind.key
        action = GuiActionSpec(
            kind=kind,
            text=parsed.text,
            keys=tuple(parsed.keys),
            target_ref=parsed.target_ref,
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
                output={"kind": kind.value},
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=outcome.error or "GUI type action failed",
                ),
            )

        return ToolResult(
            ok=True,
            output={
                "kind": kind.value,
                "typed_length": len(parsed.text) if parsed.text is not None else 0,
                "keys": list(parsed.keys),
                "screen_changed": outcome.screen_changed,
                "screenshot_ref": outcome.screenshot_ref,
            },
        )


TOOL = GuiTypeTool()


def build_tool() -> GuiTypeTool:
    """Construct the default GuiTypeTool instance."""
    return GuiTypeTool()


__all__ = ["TOOL", "GuiTypeTool", "build_tool"]
