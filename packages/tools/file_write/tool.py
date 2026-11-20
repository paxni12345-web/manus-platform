"""Workspace file creation, overwrite, and append tool.

Callers: ToolExecutor, catalog.build_toolset, and agent_core loop.
Constraints: Enforces 5 MiB limit, emits EventType.file_created, attaches FileRef.
"""

from __future__ import annotations

import asyncio
import hashlib
import mimetypes

from packages import observability as obs
from packages.contracts.common import new_file_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import FileCreated
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.file_write.schema import (
    MAX_WRITE_BYTES,
    TOOL_SPEC,
    FileWriteArgs,
)
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error

logger = obs.get_logger(__name__)


def _guess_mime(path: str) -> str:
    guessed, _ = mimetypes.guess_type(path)
    return guessed or "text/plain; charset=utf-8"


class FileWriteTool(Tool):
    """Write or append UTF-8 text to a workspace file atomically."""

    args_model = FileWriteArgs
    args_schema = FileWriteArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for file_write."""
        return TOOL_SPEC

    async def run(self, args: FileWriteArgs, ctx: ToolContext) -> ToolResult:
        """Validate bounds, write/append via SandboxBinding, and emit file_created."""
        safe_rel = validate_workspace_relative_path(args.path)
        sandbox = SandboxBinding.from_context(ctx)

        payload = args.content
        if args.append:
            before = ""
            local_target = (
                resolve_in_workspace(safe_rel, ctx.workspace_path)
                if ctx.workspace_path is not None
                else None
            )
            if local_target is not None and local_target.is_file():
                before = await asyncio.to_thread(
                    local_target.read_text, encoding="utf-8"
                )
            else:
                try:
                    existing = await sandbox.read_file(
                        safe_rel, start_line=1, end_line=None
                    )
                    before = str(existing.get("content", ""))
                except ToolExecutionError as exc:
                    if not is_not_found_error(exc):
                        raise
            payload = before + args.content

        encoded = payload.encode("utf-8")
        if len(encoded) > MAX_WRITE_BYTES:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=(
                        f"Resulting file size ({len(encoded)} bytes) exceeds "
                        f"MAX_WRITE_BYTES ({MAX_WRITE_BYTES})."
                    ),
                    hint="Write smaller chunks or target a new file path.",
                    retryable=False,
                ),
            )

        resp = await sandbox.write_file(safe_rel, payload, create_dirs=True)
        bytes_written = int(resp.get("bytes_written", len(encoded)))
        sha256 = hashlib.sha256(encoded).hexdigest()

        file_ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=safe_rel,
            mime=_guess_mime(safe_rel),
            size=bytes_written,
            storage_key=f"tasks/{ctx.resolved_task_id}/files/{safe_rel}",
            sha256=sha256,
        )
        if ctx.event_emitter is not None:
            event_payload = FileCreated(file_ref=file_ref).model_dump(mode="json")
            try:
                await ctx.event_emitter.emit(
                    ctx.resolved_task_id, EventType.file_created, event_payload
                )
            except Exception as exc:
                logger.warning("Failed emitting file_created event: %s", exc)

        return ToolResult(
            ok=True,
            output={
                "path": safe_rel,
                "bytes_written": bytes_written,
                "append": args.append,
                "sha256": sha256,
            },
            artifacts=[file_ref],
        )


TOOL = FileWriteTool()


def build_tool() -> FileWriteTool:
    """Factory returning a configured FileWriteTool instance."""
    return FileWriteTool()


__all__ = ["TOOL", "FileWriteTool", "build_tool"]
