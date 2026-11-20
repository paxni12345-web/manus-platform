"""Tool to write interactive stdin bytes to an active sandbox PTY shell session.

Callers: ToolExecutor, catalog.build_toolset, and agent_core loop.
Constraints: Appends newline if press_enter=True; closed sessions return ToolError.
"""

from __future__ import annotations

from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error
from packages.tools.shell_write_stdin.schema import TOOL_SPEC, ShellWriteStdinArgs


class ShellWriteStdinTool(Tool):
    """Send text input to a running interactive PTY shell session."""

    args_model = ShellWriteStdinArgs
    args_schema = ShellWriteStdinArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for shell_write_stdin."""
        return TOOL_SPEC

    async def run(self, args: ShellWriteStdinArgs, ctx: ToolContext) -> ToolResult:
        """Write input data to session stdin and return resulting PTY buffer chunk."""
        sandbox = SandboxBinding.from_context(ctx)
        payload = f"{args.text}\n" if args.press_enter else args.text
        try:
            resp = await sandbox.write_stdin(args.session_id, payload)
        except ToolExecutionError as exc:
            status = exc.details.get("status_code") or getattr(
                exc.__cause__, "status_code", None
            )
            if (
                is_not_found_error(exc)
                or exc.code == ErrorCode.INVALID_TRANSITION
                or status == 409
            ):
                err_code = (
                    ErrorCode.INVALID_TRANSITION
                    if status == 409 or exc.code == ErrorCode.INVALID_TRANSITION
                    else ErrorCode.NOT_FOUND_FILE
                )
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=err_code,
                        message=(
                            f"Shell session {args.session_id!r} is closed or not found."
                        ),
                        hint=(
                            "Inspect the session with shell_view or start a new one "
                            "with shell_exec."
                        ),
                        retryable=False,
                    ),
                )
            raise

        return ToolResult(
            ok=True,
            output={
                "session_id": str(resp.get("session_id", args.session_id)),
                "alive": bool(resp.get("alive", True)),
                "output": str(resp.get("output", "")),
                "cursor": int(resp.get("cursor", 0)),
                "exit_code": resp.get("exit_code"),
            },
        )


TOOL = ShellWriteStdinTool()


def build_tool() -> ShellWriteStdinTool:
    """Factory returning a configured ShellWriteStdinTool instance."""
    return ShellWriteStdinTool()


__all__ = ["TOOL", "ShellWriteStdinTool", "build_tool"]
