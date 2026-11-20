"""Isolated Python execution tool capturing stdout, tracebacks, and plot artifacts.

Callers: ToolExecutor, catalog.build_toolset, and agent_core tool_dispatcher.
Constraints: Runs in sandbox /workspace with MPLBACKEND=Agg; attaches plot FileRefs.
"""

from __future__ import annotations

import mimetypes
from typing import Literal

from packages import observability as obs
from packages.config.limits import MAX_TOOL_OUTPUT_BYTES
from packages.contracts.common import new_file_id
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import FileCreated, TerminalOutput
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.tool import ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolTimeout
from packages.tools.output_truncation import truncate_text, truncate_tool_output
from packages.tools.python_exec.schema import TOOL_NAME, TOOL_SPEC, PythonExecArgs
from packages.tools.sandbox_binding import SandboxBinding

logger = obs.get_logger(__name__)


def _guess_mime(path: str) -> str:
    guessed, _ = mimetypes.guess_type(path)
    return guessed or "application/octet-stream"


async def _emit_terminal(
    ctx: ToolContext,
    session_id: str,
    chunk: str,
    stream: Literal["stdout", "stderr"],
) -> None:
    if not chunk or ctx.event_emitter is None:
        return
    payload = TerminalOutput(
        session_id=session_id, chunk=chunk, stream=stream
    ).model_dump(mode="json")
    try:
        await ctx.event_emitter.emit(
            ctx.resolved_task_id, EventType.terminal_output, payload
        )
    except Exception as exc:
        logger.warning("Failed emitting terminal_output for python_exec: %s", exc)


async def _collect_artifacts(
    raw_paths: list[object], ctx: ToolContext
) -> list[FileRef]:
    refs: list[FileRef] = []
    for item in raw_paths:
        if not isinstance(item, str) or not item.strip():
            continue
        try:
            safe_rel = validate_workspace_relative_path(item)
        except ValueError:
            continue
        size = 0
        if ctx.workspace_path is not None:
            candidate = ctx.workspace_path / safe_rel
            if candidate.is_file():
                size = candidate.stat().st_size
        ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=safe_rel,
            mime=_guess_mime(safe_rel),
            size=size,
            storage_key=f"tasks/{ctx.resolved_task_id}/files/{safe_rel}",
        )
        refs.append(ref)
        if ctx.event_emitter is not None:
            event_payload = FileCreated(file_ref=ref).model_dump(mode="json")
            try:
                await ctx.event_emitter.emit(
                    ctx.resolved_task_id, EventType.file_created, event_payload
                )
            except Exception as exc:
                logger.warning("Failed emitting file_created for %s: %s", safe_rel, exc)
    return refs


class PythonExecTool(Tool):
    """Execute Python code inside the sandbox workspace and capture artifacts."""

    args_model = PythonExecArgs
    args_schema = PythonExecArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for python_exec."""
        return TOOL_SPEC

    async def run(self, args: PythonExecArgs, ctx: ToolContext) -> ToolResult:
        """Run Python code via SandboxBinding, capture stdout/stderr, attach plots."""
        parsed = args if isinstance(args, PythonExecArgs) else self.validate_args(args)
        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.python_exec(
            parsed.code, cwd="/workspace", timeout_s=parsed.timeout_s
        )
        if raw.get("timed_out"):
            raise ToolTimeout(
                f"Python execution timed out after {parsed.timeout_s}s",
                tool_name=TOOL_NAME,
                timeout_s=parsed.timeout_s,
                hint="Optimize long loops or increase timeout_s up to 600s.",
            )

        exit_code = int(raw.get("exit_code", 0))
        stdout = str(raw.get("stdout", ""))
        stderr = str(raw.get("stderr", ""))
        sid = f"py-{ctx.step_id}"

        await _emit_terminal(ctx, sid, stdout, "stdout")
        await _emit_terminal(ctx, sid, stderr, "stderr")

        raw_artifacts = raw.get("artifacts")
        artifact_list = raw_artifacts if isinstance(raw_artifacts, list) else []
        artifacts = await _collect_artifacts(artifact_list, ctx)

        trunc_out = await truncate_tool_output(
            stdout, ctx=ctx, tool_name=TOOL_NAME, max_bytes=MAX_TOOL_OUTPUT_BYTES
        )
        stderr_trunc = truncate_text(stderr, max_bytes=max(2048, MAX_TOOL_OUTPUT_BYTES))

        return ToolResult(
            ok=True,
            output={
                "exit_code": exit_code,
                "stdout": str(trunc_out.content),
                "stderr": str(stderr_trunc.content),
                "artifacts": [ref.path for ref in artifacts],
                "truncated": bool(
                    trunc_out.was_truncated or stderr_trunc.was_truncated
                ),
                "offload_path": trunc_out.offload_path,
            },
            artifacts=artifacts,
        )


TOOL = PythonExecTool()


def build_tool() -> PythonExecTool:
    """Instantiate default PythonExecTool for catalog discovery."""
    return PythonExecTool()


__all__ = ["TOOL", "PythonExecTool", "build_tool"]
