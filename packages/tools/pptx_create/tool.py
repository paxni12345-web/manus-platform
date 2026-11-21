"""pptx_create tool: build .pptx decks, validate layout/font, and render previews.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Returns overflow/small-font slide warnings and preview paths.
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
from packages.docgen.pptx.builder import DeckBuilder, DeckSpec
from packages.docgen.pptx.preview import render_pptx_previews
from packages.docgen.pptx.validator import validate_deck
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.pptx_create.schema import TOOL_SPEC, PptxCreateArgs

logger = obs.get_logger(__name__)
_PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


class PptxCreateTool(Tool):
    """Create a .pptx presentation, validate slides, and generate previews."""

    args_model = PptxCreateArgs
    args_schema = PptxCreateArgs

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for pptx_create."""
        return TOOL_SPEC

    async def run(self, args: PptxCreateArgs, ctx: ToolContext) -> ToolResult:
        """Build .pptx file, validate slides, render previews, and emit file_created."""
        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        target = resolve_in_workspace(safe_rel, root)

        deck = DeckSpec.from_dict(args.spec.model_dump(mode="python"))
        validation = validate_deck(deck)
        warnings = [
            f"{issue.code} ({issue.location}): {issue.message}"
            for issue in validation.issues
        ]

        DeckBuilder().build(deck, target)
        raw_bytes = target.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()

        preview_dir = target.parent / f".{target.stem}_previews"
        preview_res = render_pptx_previews(target, preview_dir)
        preview_paths = [str(p) for p in preview_res.image_paths]

        file_ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=safe_rel,
            mime=_PPTX_MIME,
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
                "slide_count": len(deck.slides),
                "bytes_written": len(raw_bytes),
                "warnings": warnings,
                "previews": preview_paths,
                "sha256": sha256,
            },
            artifacts=[file_ref],
        )
