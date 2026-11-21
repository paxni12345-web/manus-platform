"""xlsx_create tool: build .xlsx workbooks and scan for formula errors.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Blocks unsafe formulas; catches #REF!/#DIV/0!/#NAME? before delivery.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from packages import observability as obs
from packages.contracts.common import new_file_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import FileCreated
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.docgen.xlsx.builder import WorkbookBuilder
from packages.docgen.xlsx.formulas import UnsafeFormulaError
from packages.docgen.xlsx.validator import validate_xlsx_file
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.xlsx_create.schema import TOOL_SPEC, XlsxCreateArgs

logger = obs.get_logger(__name__)
_XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class XlsxCreateTool(Tool):
    """Create a validated .xlsx workbook with formula error scanning."""

    args_model = XlsxCreateArgs
    args_schema = XlsxCreateArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for xlsx_create."""
        return TOOL_SPEC

    async def run(self, args: XlsxCreateArgs, ctx: ToolContext) -> ToolResult:
        """Build .xlsx workbook, recalculate/scan formula errors, emit file_created."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)

        try:
            WorkbookBuilder().build(args.spec.model_dump(mode="python"), target)
        except UnsafeFormulaError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=str(exc),
                    hint="Use only allowlisted Excel functions.",
                    retryable=False,
                ),
            )

        val_res = validate_xlsx_file(target)
        if not val_res.ok:
            errors = [f"{f.sheet}!{f.cell}: {f.value}" for f in val_res.findings]
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=f"Workbook contains formula errors: {', '.join(errors)}",
                    hint="Fix the broken formula references before delivering.",
                    retryable=False,
                ),
            )

        raw_bytes = target.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        file_ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=safe_rel,
            mime=_XLSX_MIME,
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
                "recalculated": val_res.recalculated,
                "sha256": sha256,
            },
            artifacts=[file_ref],
        )
