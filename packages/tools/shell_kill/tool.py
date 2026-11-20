"""Tool to idempotently terminate a background or PTY sandbox shell session.

Callers: ToolExecutor, catalog.build_toolset, and agent_core loop.
Constraints: Terminates process group safely; repeated kills are idempotent.
"""

from __future__ import annotations

from packages.contracts.tool import ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error
from packages.tools.shell_kill.schema import TOOL_SPEC, ShellKillArgs


class ShellKillTool(Tool):
    """Terminate an active background or interactive sandbox shell session."""

    args_model = ShellKillArgs
    args_schema = ShellKillArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for shell_kill."""
        return TOOL_SPEC

    async def run(self, args: ShellKillArgs, ctx: ToolContext) -> ToolResult:
        """Send termination signal via SandboxBinding, idempotent on 404."""
        sandbox = SandboxBinding.from_context(ctx)
        try:
            resp = await sandbox.kill_session(args.session_id)
        except ToolExecutionError as exc:
            if is_not_found_error(exc):
                return ToolResult(
                    ok=True,
                    output={
                        "session_id": args.session_id,
                        "killed": True,
                        "already_exited": True,
                        "signal": args.signal,
                        "status": "exited",
                    },
                )
            raise

        return ToolResult(
            ok=True,
            output={
                "session_id": str(resp.get("session_id", args.session_id)),
                "killed": bool(resp.get("killed", True)),
                "already_exited": False,
                "kind": str(resp.get("kind", "session")),
                "signal": args.signal,
                "status": "exited",
            },
        )


TOOL = ShellKillTool()


def build_tool() -> ShellKillTool:
    """Factory returning a configured ShellKillTool instance."""
    return ShellKillTool()


__all__ = ["TOOL", "ShellKillTool", "build_tool"]
