"""Browser console JS evaluation tool with bounded output and untrusted wrapping.

Callers: Agent tool runner and built-in tool catalog (`packages/tools/catalog.py`).
Constraints: Serializes results to JSON, truncates large output, wraps as untrusted.
"""

from __future__ import annotations

import json
from typing import Any, Final, cast

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.untrusted_wrapper import escape_untrusted_tags, wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolTimeout
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_NAME, TOOL_SPEC, BrowserConsoleArgs

DEFAULT_MAX_OUTPUT_CHARS: Final[int] = 8_192


class BrowserConsoleTool(Tool):
    """Evaluate a JavaScript snippet in the active browser tab and return its result."""

    args_model = BrowserConsoleArgs
    args_schema = BrowserConsoleArgs

    def __init__(self, *, max_output_chars: int = DEFAULT_MAX_OUTPUT_CHARS) -> None:
        self._max_output_chars = max_output_chars

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: BrowserConsoleArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserConsoleArgs)
            else cast(BrowserConsoleArgs, self.validate_args(args))
        )

        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "console",
            {
                "action": "console",
                "script": parsed.script,
                "timeout_s": parsed.timeout_s,
            },
        )

        if bool(raw.get("timed_out")):
            raise ToolTimeout(
                f"Browser console evaluation timed out after {parsed.timeout_s}s",
                tool_name=TOOL_NAME,
                timeout_s=parsed.timeout_s,
            )

        url = str(raw.get("url") or "about:blank")
        raw_errors = raw.get("console_errors")
        console_errors = (
            [escape_untrusted_tags(str(item)) for item in raw_errors]
            if isinstance(raw_errors, list)
            else []
        )
        raw_logs = raw.get("logs")
        logs = (
            [escape_untrusted_tags(str(item)) for item in raw_logs]
            if isinstance(raw_logs, list)
            else []
        )

        if raw.get("ok") is False or raw.get("error") or raw.get("exception"):
            err_msg = escape_untrusted_tags(
                str(
                    raw.get("error")
                    or raw.get("exception")
                    or "JavaScript evaluation failed"
                )
            )
            return ToolResult(
                ok=False,
                output={
                    "url": url,
                    "logs": logs,
                    "console_errors": console_errors,
                    "content": wrap_untrusted(err_msg, source=url),
                },
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=err_msg,
                    retryable=False,
                ),
            )

        raw_result = raw.get("result")
        serialized = json.dumps(raw_result, ensure_ascii=False, default=str)
        truncated = len(serialized) > self._max_output_chars
        if truncated:
            serialized_out = serialized[: self._max_output_chars] + "...[truncated]"
            safe_result: Any = serialized_out
        else:
            serialized_out = serialized
            safe_result = json.loads(serialized)

        safe_serialized = escape_untrusted_tags(serialized_out)
        wrapped = wrap_untrusted(safe_serialized, source=url)

        return ToolResult(
            ok=True,
            output={
                "url": url,
                "result": safe_result,
                "serialized": safe_serialized,
                "logs": logs,
                "console_errors": console_errors,
                "truncated": truncated,
                "content": wrapped,
            },
        )


TOOL = BrowserConsoleTool()


def build_tool() -> BrowserConsoleTool:
    """Construct the default BrowserConsoleTool instance."""
    return BrowserConsoleTool()


__all__ = [
    "DEFAULT_MAX_OUTPUT_CHARS",
    "TOOL",
    "BrowserConsoleTool",
    "build_tool",
]
