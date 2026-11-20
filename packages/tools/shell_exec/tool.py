"""Shell command execution tool backed by hardened SandboxBinding.

Callers: ToolExecutor, catalog.build_toolset, and agent_core loop.
Constraints: Enforces command_policy before execution; streams and truncates output.
"""

from __future__ import annotations

from typing import Literal

from packages import observability as obs
from packages.config.limits import MAX_TOOL_OUTPUT_BYTES
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import TerminalOutput
from packages.contracts.tool import ToolResult, ToolSpec
from packages.security.command_policy import CommandDecision, evaluate_command
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import NeedsApproval, PolicyDenied, ToolTimeout
from packages.tools.output_truncation import truncate_text, truncate_tool_output
from packages.tools.sandbox_binding import SandboxBinding
from packages.tools.shell_exec.schema import TOOL_NAME, TOOL_SPEC, ShellExecArgs

logger = obs.get_logger(__name__)


async def _emit_stream(
    ctx: ToolContext, session_id: str, chunk: str, stream: str
) -> None:
    if not chunk or ctx.event_emitter is None:
        return
    stream_name: Literal["stdout", "stderr"] = (
        "stderr" if stream == "stderr" else "stdout"
    )
    payload = TerminalOutput(
        session_id=session_id, chunk=chunk, stream=stream_name
    ).model_dump(mode="json")
    try:
        await ctx.event_emitter.emit(
            ctx.resolved_task_id, EventType.terminal_output, payload
        )
    except Exception as exc:
        logger.warning("Failed emitting terminal_output event: %s", exc)


class ShellExecTool(Tool):
    """Execute shell commands inside the workspace sandbox with policy checks."""

    args_model = ShellExecArgs
    args_schema = ShellExecArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for shell_exec."""
        return TOOL_SPEC

    async def run(self, args: ShellExecArgs, ctx: ToolContext) -> ToolResult:
        """Validate policy, run command in sandbox, stream logs, and truncate output."""
        assessment = evaluate_command(args.command)
        if assessment.decision == CommandDecision.deny:
            raise PolicyDenied(
                assessment.reason,
                policy=assessment.matched_rule or "command_policy",
                hint="Use a safe workspace-scoped command instead.",
            )
        if assessment.decision == CommandDecision.needs_approval:
            raise NeedsApproval(
                assessment.reason,
                action=args.command[:160],
                risk=assessment.risk,
                details={"rule": assessment.matched_rule},
                hint="Request explicit user approval before running this command.",
            )

        sandbox = SandboxBinding.from_context(ctx)
        cwd = "/workspace" if args.cwd in (None, ".") else f"/workspace/{args.cwd}"
        raw = await sandbox.exec_shell(
            args.command,
            cwd=cwd,
            timeout_s=args.timeout_s,
            background=args.background,
            session_id=args.session_id,
        )
        if raw.get("timed_out"):
            raise ToolTimeout(
                f"Command timed out after {args.timeout_s}s",
                tool_name=TOOL_NAME,
                timeout_s=args.timeout_s,
                hint=(
                    "Narrow command scope or run long-lived jobs with background=True."
                ),
            )

        stdout = str(raw.get("stdout", ""))
        stderr = str(raw.get("stderr", ""))
        raw_sid = raw.get("session_id")
        session_id = str(raw_sid) if raw_sid is not None else None
        event_sid = session_id or f"step-{ctx.step_id}"

        await _emit_stream(ctx, event_sid, stdout, "stdout")
        await _emit_stream(ctx, event_sid, stderr, "stderr")

        trunc = await truncate_tool_output(
            stdout, ctx=ctx, tool_name=TOOL_NAME, max_bytes=MAX_TOOL_OUTPUT_BYTES
        )
        stderr_budget = max(1024, MAX_TOOL_OUTPUT_BYTES // 4)
        stderr_trunc = truncate_text(stderr, max_bytes=stderr_budget)
        was_truncated = bool(
            raw.get("truncated", False)
            or trunc.was_truncated
            or stderr_trunc.was_truncated
        )

        return ToolResult(
            ok=True,
            output={
                "exit_code": int(raw.get("exit_code", 0)),
                "stdout": str(trunc.content),
                "stderr": str(stderr_trunc.content),
                "session_id": session_id,
                "background": args.background,
                "truncated": was_truncated,
                "offload_path": trunc.offload_path,
                "duration_ms": int(raw.get("duration_ms", 0)),
            },
        )


TOOL = ShellExecTool()


def build_tool() -> ShellExecTool:
    """Factory returning a configured ShellExecTool instance."""
    return ShellExecTool()


__all__ = ["TOOL", "ShellExecTool", "build_tool"]
