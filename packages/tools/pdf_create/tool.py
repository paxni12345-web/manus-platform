"""pdf_create tool: build PDFs from PdfSpec, templates, or HTML and validate glyphs.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Validates fonts, Thai glyphs, and page count via docgen/pdf/validator.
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
from packages.docgen.pdf.builder import PdfBuilder
from packages.docgen.pdf.from_html import html_to_pdf
from packages.docgen.pdf.templates import render_pdf_template
from packages.docgen.pdf.validator import validate_pdf_file
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.pdf_create.schema import TOOL_SPEC, PdfCreateArgs

logger = obs.get_logger(__name__)


class PdfCreateTool(Tool):
    """Create a validated .pdf file from PdfSpec, template, or HTML."""

    args_model = PdfCreateArgs
    args_schema = PdfCreateArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for pdf_create."""
        return TOOL_SPEC

    async def run(self, args: PdfCreateArgs, ctx: ToolContext) -> ToolResult:
        """Render PDF, validate fonts/Thai glyphs, and emit file_created."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)

        if args.html is not None:
            html_res = html_to_pdf(args.html, target)
            if not html_res.ok:
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.INTERNAL_ERROR,
                        message=html_res.error or "HTML to PDF conversion failed",
                        retryable=False,
                    ),
                )
        else:
            spec_dict = dict(args.spec or {})
            if args.template is not None:
                spec_dict = render_pdf_template(args.template, spec_dict)
            PdfBuilder().build(spec_dict, target)

        val_res = validate_pdf_file(target)
        raw_bytes = target.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()

        file_ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=safe_rel,
            mime="application/pdf",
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
                "page_count": val_res.page_count,
                "fonts": val_res.fonts,
                "warnings": [i.message for i in val_res.issues],
                "sha256": sha256,
            },
            artifacts=[file_ref],
        )
