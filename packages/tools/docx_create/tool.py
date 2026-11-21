"""docx_create tool: build and validate .docx documents via packages/docgen.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Enforces workspace path guard, validates blocks, emits file_created.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from packages import observability as obs
from packages.contracts.common import new_file_id
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import FileCreated
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.tool import ToolResult, ToolSpec
from packages.docgen.docx.builder import DocBuilder
from packages.docgen.docx.validator import validate_docx_spec
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.docx_create.schema import TOOL_SPEC, DocxCreateArgs

logger = obs.get_logger(__name__)
_DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class DocxCreateTool(Tool):
    """Create a validated .docx document from a structured block specification."""

    args_model = DocxCreateArgs
    args_schema = DocxCreateArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for docx_create."""
        return TOOL_SPEC

    async def run(self, args: DocxCreateArgs, ctx: ToolContext) -> ToolResult:
        """Build .docx file, run structural validator, and emit file_created."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)

        spec_dict = args.spec.model_dump(mode="python")
        validation = validate_docx_spec(spec_dict.get("blocks", []))
        warnings = [
            f"{issue.code} ({issue.location}): {issue.message}"
            for issue in validation.issues
        ]

        DocBuilder().build(spec_dict, target)
        raw_bytes = target.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()

        file_ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=safe_rel,
            mime=_DOCX_MIME,
            size=len(raw_bytes),
            storage_key=f"tasks/{ctx.resolved_task_id}/files/{safe_rel}",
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
            output={
                "path": safe_rel,
                "bytes_written": len(raw_bytes),
                "warnings": warnings,
                "sha256": sha256,
            },
            artifacts=[file_ref],
        )
