"""image_generate tool: server-side image generation with moderation and cost cap.

Callers: ToolExecutor and agent_core dispatcher.
Constraints: Keys stay server-side; enforces per-task image count/cost limit.
"""

from __future__ import annotations

import hashlib
from decimal import Decimal
from pathlib import Path
from typing import Final

from packages import observability as obs
from packages.contracts.common import new_file_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.tools import FileCreated
from packages.contracts.files import FileRef, validate_workspace_relative_path
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.path_guard import DEFAULT_WORKSPACE_ROOT, resolve_in_workspace
from packages.tools.base import Tool, ToolContext
from packages.tools.image_generate.moderation import check_prompt_moderation
from packages.tools.image_generate.providers.base import (
    ImageProvider,
    ImageProviderError,
)
from packages.tools.image_generate.schema import TOOL_SPEC, ImageGenerateArgs

logger = obs.get_logger(__name__)
DEFAULT_COST_PER_IMAGE_USD: Final[Decimal] = Decimal("0.04")
DEFAULT_TASK_BUDGET_USD: Final[Decimal] = Decimal("0.50")


class ImageGenerateTool(Tool):
    """Generate images via a server-side ImageProvider after moderation."""

    args_model = ImageGenerateArgs
    args_schema = ImageGenerateArgs

    def __init__(
        self,
        *,
        provider: ImageProvider | None = None,
        cost_per_image_usd: Decimal = DEFAULT_COST_PER_IMAGE_USD,
        max_task_cost_usd: Decimal = DEFAULT_TASK_BUDGET_USD,
    ) -> None:
        self._provider = provider
        self._cost_per_image = cost_per_image_usd
        self._max_task_cost = max_task_cost_usd

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for image_generate."""
        return TOOL_SPEC

    async def run(self, args: ImageGenerateArgs, ctx: ToolContext) -> ToolResult:
        """Moderate prompt, enforce per-task cost cap, generate & save images."""
        mod = check_prompt_moderation(args.prompt)
        if not mod.allowed:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.TOOL_POLICY_DENIED,
                    message=mod.reason or "Prompt blocked by moderation.",
                    retryable=False,
                ),
            )

        spent = Decimal(str(ctx.extra.get("image_cost_usd", "0")))
        projected = spent + (self._cost_per_image * args.n)
        if projected > self._max_task_cost:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.QUOTA_EXCEEDED,
                    message=(
                        f"Projected image cost ${projected} exceeds per-task "
                        f"limit ${self._max_task_cost}."
                    ),
                    retryable=False,
                ),
            )

        provider = self._provider or ctx.extra.get("image_provider")
        if provider is None:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="No server-side ImageProvider configured.",
                    retryable=False,
                ),
            )

        try:
            generated = await provider.generate(
                args.prompt, size=args.size, n=args.n, style=args.style
            )
        except ImageProviderError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message=str(exc),
                    retryable=exc.retryable,
                ),
            )

        safe_rel = validate_workspace_relative_path(args.path)
        root: str | Path = ctx.workspace_path or DEFAULT_WORKSPACE_ROOT
        base_target = resolve_in_workspace(safe_rel, root)
        base_target.parent.mkdir(parents=True, exist_ok=True)

        artifacts: list[FileRef] = []
        paths: list[str] = []
        for idx, img in enumerate(generated):
            stem = str(Path(safe_rel).with_suffix(""))
            ext = Path(safe_rel).suffix or ".png"
            rel_i = safe_rel if len(generated) == 1 else f"{stem}_{idx + 1}{ext}"
            target_i = resolve_in_workspace(rel_i, root)
            target_i.parent.mkdir(parents=True, exist_ok=True)
            target_i.write_bytes(img.data)
            sha256 = hashlib.sha256(img.data).hexdigest()
            ref = FileRef(
                id=new_file_id(),
                task_id=ctx.resolved_task_id,
                path=rel_i,
                mime=img.mime,
                size=len(img.data),
                storage_key=f"tasks/{ctx.resolved_task_id}/files/{rel_i}",
                sha256=sha256,
            )
            artifacts.append(ref)
            paths.append(rel_i)
            if ctx.event_emitter is not None:
                payload = FileCreated(file_ref=ref).model_dump(mode="json")
                try:
                    await ctx.event_emitter.emit(
                        ctx.resolved_task_id, EventType.file_created, payload
                    )
                except Exception as exc:
                    logger.warning("Failed emitting file_created event: %s", exc)

        ctx.extra["image_cost_usd"] = str(projected)
        return ToolResult(
            ok=True,
            output={"paths": paths, "count": len(paths), "cost_usd": str(projected)},
            artifacts=artifacts,
        )
