"""Task completion tool validating deliverables and plan status before task_done.

Callers: ToolExecutor, catalog.build_toolset, and agent_core tool_dispatcher.
Constraints: Verifies deliverable files exist; requires assumptions if todos incomplete.
"""

from __future__ import annotations

import mimetypes
from collections.abc import Sequence

from packages import observability as obs
from packages.contracts.common import new_file_id
from packages.contracts.errors import ErrorCode
from packages.contracts.events.base import EventType
from packages.contracts.events.lifecycle import TaskDone
from packages.contracts.files import FileRef
from packages.contracts.plan import Plan, TodoItem, TodoStatus
from packages.contracts.tool import (
    DeliverableSpec,
    FinishPort,
    ToolError,
    ToolResult,
    ToolSpec,
)
from packages.tools.base import Tool, ToolContext
from packages.tools.errors import ToolExecutionError
from packages.tools.finish.schema import TOOL_SPEC, FinishArgs
from packages.tools.sandbox_binding import SandboxBinding, is_not_found_error

logger = obs.get_logger(__name__)


def _guess_mime(path: str) -> str:
    guessed, _ = mimetypes.guess_type(path)
    return guessed or "application/octet-stream"


def _find_incomplete_todos(ctx: ToolContext) -> list[str]:
    raw_plan = ctx.extra.get("current_plan") or ctx.extra.get("plan")
    items: Sequence[TodoItem] = ()
    if isinstance(raw_plan, Plan):
        items = raw_plan.items
    elif isinstance(raw_plan, list):
        items = [it for it in raw_plan if isinstance(it, TodoItem)]
    return [it.id for it in items if it.status != TodoStatus.done]


async def _verify_workspace_deliverables(
    specs: Sequence[DeliverableSpec], ctx: ToolContext
) -> tuple[list[FileRef], list[str]]:
    refs: list[FileRef] = []
    missing: list[str] = []
    for spec in specs:
        exists = False
        size = 0
        if ctx.workspace_path is not None:
            candidate = ctx.workspace_path / spec.path
            if candidate.is_file():
                exists = True
                size = candidate.stat().st_size
        if not exists and ctx.sandbox is not None:
            sandbox = SandboxBinding.from_context(ctx)
            try:
                resp = await sandbox.read_file(spec.path, start_line=1, end_line=1)
                exists = True
                size = int(resp.get("size", len(str(resp.get("content", "")))))
            except ToolExecutionError as exc:
                if not is_not_found_error(exc):
                    raise
        if not exists:
            missing.append(spec.path)
            continue
        refs.append(
            FileRef(
                id=new_file_id(),
                task_id=ctx.resolved_task_id,
                path=spec.path,
                mime=_guess_mime(spec.path),
                size=size,
                storage_key=f"tasks/{ctx.resolved_task_id}/files/{spec.path}",
                is_deliverable=True,
            )
        )
    return refs, missing


class FinishTool(Tool):
    """Verify deliverables and todo state, mark deliverables, and emit task_done."""

    args_model = FinishArgs
    args_schema = FinishArgs

    def __init__(self, *, finish_port: FinishPort | None = None) -> None:
        self._finish_port = finish_port

    def spec(self) -> ToolSpec:
        """Return canonical ToolSpec metadata for finish."""
        return TOOL_SPEC

    async def run(self, args: FinishArgs, ctx: ToolContext) -> ToolResult:
        """Validate deliverables and plan state, mark is_deliverable, emit task_done."""
        parsed = args if isinstance(args, FinishArgs) else self.validate_args(args)

        incomplete_ids = _find_incomplete_todos(ctx)
        if incomplete_ids and not parsed.assumptions:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message=(
                        "Cannot finish task while todo items remain incomplete "
                        f"({', '.join(incomplete_ids)}) without justification in "
                        "assumptions."
                    ),
                    hint=(
                        "Complete remaining todo items via todo_update or explain "
                        "deferred items in the 'assumptions' list."
                    ),
                    retryable=False,
                ),
            )

        port = self._finish_port or ctx.finish_port
        if port is not None:
            validation = await port.validate_and_finalize(
                ctx.resolved_task_id,
                parsed.summary,
                list(parsed.deliverables),
                list(parsed.assumptions),
            )
            if not validation.ok or validation.missing_paths:
                missing_str = ", ".join(validation.missing_paths or validation.errors)
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=f"Deliverable validation failed: {missing_str}",
                        hint="Verify all declared deliverable paths exist.",
                        retryable=False,
                    ),
                )
            deliverables = [
                ref.model_copy(update={"is_deliverable": True})
                for ref in validation.deliverables
            ]
        else:
            deliverables, missing = await _verify_workspace_deliverables(
                parsed.deliverables, ctx
            )
            if missing:
                return ToolResult(
                    ok=False,
                    error=ToolError(
                        code=ErrorCode.NOT_FOUND_FILE,
                        message=(
                            "Declared deliverable files do not exist in /workspace: "
                            f"{', '.join(missing)}"
                        ),
                        hint="Write and verify all deliverable files before finish.",
                        retryable=False,
                    ),
                )

        if ctx.event_emitter is not None:
            done_payload = TaskDone(
                summary=parsed.summary,
                deliverables=deliverables,
                assumptions=list(parsed.assumptions),
            ).model_dump(mode="json")
            try:
                await ctx.event_emitter.emit(
                    ctx.resolved_task_id, EventType.task_done, done_payload
                )
            except Exception as exc:
                logger.warning("Failed emitting task_done event: %s", exc)

        return ToolResult(
            ok=True,
            output={
                "summary": parsed.summary,
                "deliverables": [ref.path for ref in deliverables],
                "assumptions": list(parsed.assumptions),
            },
            artifacts=deliverables,
        )


TOOL = FinishTool()


def build_tool() -> FinishTool:
    """Instantiate default FinishTool for catalog discovery."""
    return FinishTool()


__all__ = ["TOOL", "FinishTool", "build_tool"]
