"""file_convert tool: convert workspace files with timeout-guarded subprocesses.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Delegates docx/pptx/xlsx/md/html to docgen.convert.
"""

from __future__ import annotations

import hashlib
import subprocess
from collections.abc import Callable
from pathlib import Path

from packages import observability as obs
from packages.contracts.common import new_file_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import FileCreated
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.docgen.convert import SUPPORTED_CONVERSIONS, convert_document
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.file_convert.schema import TOOL_SPEC, FileConvertArgs

logger = obs.get_logger(__name__)
ProcessFactory = Callable[..., subprocess.Popen[bytes]]


class FileConvertTool(Tool):
    """Convert workspace documents/images between supported formats."""

    args_model = FileConvertArgs
    args_schema = FileConvertArgs

    def __init__(
        self,
        *,
        timeout_s: int = 60,
        popen_factory: ProcessFactory | None = None,
    ) -> None:
        self._timeout_s = timeout_s
        self._popen_factory = popen_factory

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for file_convert."""
        return TOOL_SPEC

    async def run(self, args: FileConvertArgs, ctx: ToolContext) -> ToolResult:
        """Convert source file to args.to and emit file_created."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        source = resolve_in_workspace(safe_rel, root)

        if not source.is_file():
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.NOT_FOUND_FILE,
                    message=f"Source file not found: {safe_rel}",
                    retryable=False,
                ),
            )

        src_ext = source.suffix.lstrip(".").lower()
        dst_ext = args.to.lower()
        if (src_ext, dst_ext) not in SUPPORTED_CONVERSIONS:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"Unsupported conversion: {src_ext} -> {dst_ext}",
                    retryable=False,
                ),
            )

        conv = convert_document(
            source,
            dst_ext,
            timeout_s=self._timeout_s,
            popen_factory=self._popen_factory,
        )
        if not conv.ok or conv.output_path is None:
            code = (
                ErrorCode.TOOL_TIMEOUT if conv.timed_out else ErrorCode.INTERNAL_ERROR
            )
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=code,
                    message=conv.error or "Conversion failed",
                    retryable=conv.timed_out,
                ),
            )

        out_rel = str(Path(safe_rel).with_suffix(f".{dst_ext}"))
        raw_bytes = conv.output_path.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        file_ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=out_rel,
            mime="application/octet-stream",
            size=len(raw_bytes),
            storage_key=f"tasks/{ctx.resolved_task_id}/files/{out_rel}",
            sha256=sha256,
        )
        if ctx.event_emitter is not None:
            payload = FileCreated(file_ref=file_ref).model_dump(mode="json")
            try:
                await ctx.event_emitter.emit(
                    ctx.resolved_task_id, EventType.file_created, payload
                )
            except Exception as exc:
                logger.warning("Failed emitting file_created event: %s", exc)

        return ToolResult(
            ok=True,
            output={"path": out_rel, "bytes_written": len(raw_bytes), "sha256": sha256},
            artifacts=[file_ref],
        )
