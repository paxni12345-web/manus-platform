"""GUI wait-for tool polling screen text or elements via GuiToolExecutorPort."""

from __future__ import annotations

import asyncio
import time
from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.gui import GuiToolExecutorPort
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import SandboxUnavailable

from .schema import TOOL_SPEC, GuiWaitForArgs


def _resolve_executor(ctx: ToolContext) -> tuple[GuiToolExecutorPort, str]:
    executor = ctx.extra.get("gui_executor")
    if not isinstance(executor, GuiToolExecutorPort):
        raise SandboxUnavailable(
            "GUI executor port is not configured on ToolContext.extra['gui_executor']",
            sandbox_id=str(ctx.sandbox_id) if ctx.sandbox_id else None,
        )
    session_id = str(ctx.extra.get("gui_session_id") or ctx.task_id)
    return executor, session_id


class GuiWaitForTool(Tool):
    """Poll the GUI screen until expected text or element appears or timeout."""

    args_model = GuiWaitForArgs
    args_schema = GuiWaitForArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: GuiWaitForArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, GuiWaitForArgs)
            else cast(GuiWaitForArgs, self.validate_args(args))
        )
        executor, session_id = _resolve_executor(ctx)
        deadline = time.monotonic() + parsed.timeout_s
        attempts = 0

        while True:
            attempts += 1
            text_matched = parsed.text is None
            if parsed.text is not None:
                screen_text = await executor.read_screen(session_id)
                text_matched = parsed.text in screen_text

            element_ref: str | None = None
            element_matched = parsed.element_description is None
            if parsed.element_description is not None:
                element_ref = await executor.find_element(
                    session_id, parsed.element_description
                )
                element_matched = element_ref is not None

            if text_matched and element_matched:
                return ToolResult(
                    ok=True,
                    output={
                        "matched": True,
                        "attempts": attempts,
                        "target_ref": element_ref,
                        "text": parsed.text,
                    },
                )

            if time.monotonic() >= deadline:
                return ToolResult(
                    ok=False,
                    output={
                        "matched": False,
                        "attempts": attempts,
                        "timeout_s": parsed.timeout_s,
                    },
                    error=ToolError(
                        code=ErrorCode.TOOL_TIMEOUT,
                        message="Timed out waiting for GUI condition",
                        retryable=True,
                    ),
                )

            await asyncio.sleep(parsed.poll_interval_s)


TOOL = GuiWaitForTool()


def build_tool() -> GuiWaitForTool:
    """Construct the default GuiWaitForTool instance."""
    return GuiWaitForTool()


__all__ = ["TOOL", "GuiWaitForTool", "build_tool"]
