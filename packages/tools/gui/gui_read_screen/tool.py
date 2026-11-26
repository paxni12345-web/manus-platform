"""GUI read-screen tool returning untrusted-wrapped OCR/a11y text."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.gui import GuiToolExecutorPort
from packages.contracts.tool import ToolResult, ToolSpec
from packages.security.untrusted_wrapper import wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import SandboxUnavailable

from .schema import TOOL_SPEC, GuiReadScreenArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


class GuiReadScreenTool(Tool):
    """Read redacted OCR and accessibility text from the active GUI screen."""

    args_model = GuiReadScreenArgs
    args_schema = GuiReadScreenArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiReadScreenArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiReadScreenArgs)
            else cast(GuiReadScreenArgs, self.validate_args(args))
        )
        executor, session_id = _resolve_executor(ctx)
        raw_text = await executor.read_screen(session_id)
        truncated = raw_text[: parsed.max_chars]
        return ToolResult(
            ok=True,
            output={
                "char_count": len(truncated),
                "truncated": len(raw_text) > parsed.max_chars,
                "content": wrap_untrusted(truncated, source="gui_screen"),
            },
        )


TOOL = GuiReadScreenTool()


def build_tool() -> GuiReadScreenTool:
    """Construct the default GuiReadScreenTool instance."""
    return GuiReadScreenTool()


__all__ = ["TOOL", "GuiReadScreenTool", "build_tool"]
