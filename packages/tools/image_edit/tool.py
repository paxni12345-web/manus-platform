"""image_edit tool: edit/mask/remove-bg via provider without overwriting original.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Enforces moderation and guarantees output_path != source path.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Protocol, runtime_checkable

from packages import observability as obs
from packages.contracts.common import new_file_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import FileCreated
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.image_edit.schema import TOOL_SPEC, ImageEditArgs
from packages.tools.image_generate.moderation import check_prompt_moderation

logger = obs.get_logger(__name__)


@runtime_checkable
class ImageEditProvider(Protocol):
    """Server-side image editing provider protocol."""

    async def edit(
        self,
        image_bytes: bytes,
        instruction: str,
        *,
        mask_bytes: bytes | None = None,
    ) -> bytes:
        """Return edited image bytes."""


def _default_edited_rel(src_rel: str) -> str:
    p = Path(src_rel)
    suffix = p.suffix or ".png"
    candidate = str(p.with_name(f"{p.stem}_edited{suffix}"))
    return candidate


class ImageEditTool(Tool):
    """Edit an existing workspace image and write to a new non-overwriting path."""

    args_model = ImageEditArgs
    args_schema = ImageEditArgs

    def __init__(self, *, provider: ImageEditProvider | None = None) -> None:
        self._provider = provider

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for image_edit."""
        return TOOL_SPEC

    async def run(self, args: ImageEditArgs, ctx: ToolContext) -> ToolResult:
        """Validate source, moderate instruction, edit via provider, write new file."""
        mod = check_prompt_moderation(args.instruction)
        if not mod.allowed:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.TOOL_POLICY_DENIED,
                    message=mod.reason or "Instruction blocked by moderation.",
                    retryable=False,
                ),
            )

        src_rel = validate_workspace_relative_path(args.path)
        out_rel = (
            validate_workspace_relative_path(args.output_path)
            if args.output_path is not None
            else _default_edited_rel(src_rel)
        )
        if out_rel == src_rel:
            out_rel = _default_edited_rel(src_rel)

        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        src_path = resolve_in_workspace(src_rel, root)
        if not src_path.is_file():
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.NOT_FOUND_FILE,
                    message=f"Source image not found: {src_rel}",
                    retryable=False,
                ),
            )

        mask_bytes: bytes | None = None
        if args.mask is not None:
            mask_path = resolve_in_workspace(args.mask, root)
            if not mask_path.is_file():
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=f"Mask image not found: {args.mask}",
                        retryable=False,
                    ),
                )
            mask_bytes = mask_path.read_bytes()

        provider = self._provider or ctx.extra.get("image_edit_provider")
        if provider is None:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="No server-side ImageEditProvider configured.",
                    retryable=False,
                ),
            )

        edited_bytes = await provider.edit(
            src_path.read_bytes(), args.instruction, mask_bytes=mask_bytes
        )
        out_path = resolve_in_workspace(out_rel, root)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(edited_bytes)

        sha256 = hashlib.sha256(edited_bytes).hexdigest()
        ref = FileRef(
            id=new_file_id(),
            task_id=ctx.resolved_task_id,
            path=out_rel,
            mime="image/png",
            size=len(edited_bytes),
            storage_key=f"tasks/{ctx.resolved_task_id}/files/{out_rel}",
            sha256=sha256,
        )
        if ctx.event_emitter is not None:
            payload = FileCreated(file_ref=ref).model_dump(mode="json")
            try:
                await ctx.event_emitter.emit(
                    ctx.resolved_task_id, EventType.file_created, payload
                )
            except Exception as exc:
                logger.warning("Failed emitting file_created event: %s", exc)

        return ToolResult(
            ok=True,
            output={"source_path": src_rel, "path": out_rel, "sha256": sha256},
            artifacts=[ref],
        )
