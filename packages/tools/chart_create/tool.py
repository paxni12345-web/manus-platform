"""chart_create tool: render ChartSpec into PNG, SVG, or interactive HTML.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Uses packages/docgen/charts renderers and emits file_created.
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
from packages.docgen.charts.render_matplotlib import render_chart_matplotlib
from packages.docgen.charts.render_plotly import render_chart_plotly
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.chart_create.schema import TOOL_SPEC, ChartCreateArgs

logger = obs.get_logger(__name__)
_MIME_MAP = {
    "png": "image/png",
    "svg": "image/svg+xml",
    "html": "text/html; charset=utf-8",
}


class ChartCreateTool(Tool):
    """Render a ChartSpec to PNG, SVG, or interactive HTML in the workspace."""

    args_model = ChartCreateArgs
    args_schema = ChartCreateArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for chart_create."""
        return TOOL_SPEC

    async def run(self, args: ChartCreateArgs, ctx: ToolContext) -> ToolResult:
        """Render chart artifact and emit file_created."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)

        if args.format == "html":
            render_chart_plotly(args.spec, target, fmt="html")
        else:
            render_chart_matplotlib(args.spec, target, fmt=args.format)

        raw_bytes = target.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        file_ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=safe_rel,
            mime=_MIME_MAP[args.format],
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
                "format": args.format,
                "bytes_written": len(raw_bytes),
                "sha256": sha256,
            },
            artifacts=[file_ref],
        )
