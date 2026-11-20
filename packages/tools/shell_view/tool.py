"""Tool to inspect trailing output and status of a sandbox shell session.

Callers: ToolExecutor, catalog.build_toolset, and agent_core loop.
Constraints: Read-only; maps missing sessions cleanly to structured ToolError.
"""

from __future__ import annotations

from packages.config.limits import MAX_TOOL_OUTPUT_BYTES
from packages.contracts.errors import ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.output_truncation import truncate_tool_output
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error
from packages.tools.shell_view.schema import TOOL_NAME, TOOL_SPEC, ShellViewArgs


class ShellViewTool(Tool):
    """Inspect buffered output and alive/exited status of a shell session."""

    args_model = ShellViewArgs
    args_schema = ShellViewArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for shell_view."""
        return TOOL_SPEC

    async def run(self, args: ShellViewArgs, ctx: ToolContext) -> ToolResult:
        """Query ToolServer /shell/{session_id}/view and return tailed output."""
        sandbox = SandboxBinding.from_context(ctx)
        try:
            resp = await sandbox.request(
                "GET",
                f"/shell/{args.session_id}/view",
                params={"cursor": 0},
                idempotent=True,
            )
        except ToolExecutionError as exc:
            if is_not_found_error(exc):
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=f"Shell session not found: {args.session_id!r}",
                        hint="Verify the session_id returned by shell_exec.",
                        retryable=False,
                    ),
                )
            raise

        raw_out = str(resp.get("output", ""))
        lines = raw_out.splitlines()
        tailed_lines = lines[-args.tail_lines :] if lines else []
        tailed_text = "\n".join(tailed_lines)
        trunc = await truncate_tool_output(
            tailed_text, ctx=ctx, tool_name=TOOL_NAME, max_bytes=MAX_TOOL_OUTPUT_BYTES
        )
        alive = bool(resp.get("alive", False))
        return ToolResult(
            ok=True,
            output={
                "session_id": str(resp.get("session_id", args.session_id)),
                "status": "running" if alive else "exited",
                "alive": alive,
                "output": str(trunc.content),
                "total_lines": len(lines),
                "returned_lines": len(tailed_lines),
                "truncated": len(lines) > args.tail_lines or trunc.was_truncated,
                "offload_path": trunc.offload_path,
                "cursor": int(resp.get("cursor", 0)),
                "exit_code": resp.get("exit_code"),
            },
        )


TOOL = ShellViewTool()


def build_tool() -> ShellViewTool:
    """Factory returning a configured ShellViewTool instance."""
    return ShellViewTool()


__all__ = ["TOOL", "ShellViewTool", "build_tool"]
