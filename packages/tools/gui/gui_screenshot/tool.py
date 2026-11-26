"""GUI screenshot tool capturing masked screen state via GuiToolExecutorPort."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.gui import GuiActionKind, GuiActionSpec, GuiToolExecutorPort
from packages.contracts.tool import PauseSignal, ToolError, ToolResult, ToolSpec
from packages.security.untrusted_wrapper import wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import SandboxUnavailable

from .schema import TOOL_SPEC, GuiScreenshotArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


class GuiScreenshotTool(Tool):
    """Capture a screenshot of the active GUI session with sensitive masking."""

    args_model = GuiScreenshotArgs
    args_schema = GuiScreenshotArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiScreenshotArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiScreenshotArgs)
            else cast(GuiScreenshotArgs, self.validate_args(args))
        )
        executor, session_id = _resolve_executor(ctx)
        action = GuiActionSpec(
            kind=GuiActionKind.screenshot,
            amount=1 if parsed.mask_sensitive else 0,
        )
        outcome = await executor.execute_gui_action(session_id, action)

        if outcome.takeover_required is not None:
            return ToolResult(
                ok=True,
                output={
                    "takeover_required": outcome.takeover_required.value,
                    "screenshot_ref": outcome.screenshot_ref,
                    "masked": outcome.masked,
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
                    "screenshot_ref": outcome.screenshot_ref,
                    "masked": outcome.masked,
                },
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=outcome.error or "Failed to capture GUI screenshot",
                ),
            )

        ocr_wrapped = (
            wrap_untrusted(outcome.ocr_text, source="gui_screen")
            if parsed.include_ocr and outcome.ocr_text
            else ""
        )
        return ToolResult(
            ok=True,
            output={
                "screenshot_ref": outcome.screenshot_ref,
                "masked": outcome.masked,
                "screen_changed": outcome.screen_changed,
                "ocr_content": ocr_wrapped,
            },
        )


TOOL = GuiScreenshotTool()


def build_tool() -> GuiScreenshotTool:
    """Construct the default GuiScreenshotTool instance."""
    return GuiScreenshotTool()


__all__ = ["TOOL", "GuiScreenshotTool", "build_tool"]
