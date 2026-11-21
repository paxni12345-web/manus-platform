"""Request takeover tool pausing agent execution for human browser control."""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import PauseSignal, ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, RequestTakeoverArgs


class RequestTakeoverTool(Tool):
    """Pause agent loop and request human takeover on captcha/login/2FA/manual gates."""

    args_model = RequestTakeoverArgs
    args_schema = RequestTakeoverArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self, args: RequestTakeoverArgs | dict[str, Any], ctx: ToolContext
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, RequestTakeoverArgs)
            else cast(RequestTakeoverArgs, self.validate_args(args))
        )
        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "request_takeover",
            {
                "task_id": str(ctx.task_id),
                "reason": parsed.reason,
                "message": parsed.message,
                "timeout_s": parsed.timeout_s,
            },
        )
        status = str(raw.get("status") or "waiting_user")
        if status == "expired":
            return ToolResult(
                ok=False,
                output={
                    "summary": f"Takeover timed out after {parsed.timeout_s}s.",
                    "task_status": "expired",
                },
                error=ToolError(
                    code=ErrorCode.TOOL_TIMEOUT,
                    message="takeover_expired",
                ),
            )
        if status == "released":
            return ToolResult(
                ok=True,
                output={
                    "summary": "User completed takeover and released browser control.",
                    "task_status": "resumed",
                    "reason": parsed.reason,
                },
            )
        ctx.extra["task_status"] = "waiting_user"
        return ToolResult(
            ok=True,
            output={
                "summary": f"Paused for takeover ({parsed.reason}): {parsed.message}",
                "task_status": "waiting_user",
                "reason": parsed.reason,
            },
            pause_signal=PauseSignal(reason="takeover_required", action=parsed.reason),
        )


def build_tool() -> RequestTakeoverTool:
    """Instantiate RequestTakeoverTool."""
    return RequestTakeoverTool()


TOOL = build_tool()
