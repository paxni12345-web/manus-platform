"""memory_forget tool using ToolContext DI (never imports packages/memory directly).

Callers: ToolCatalog/ToolExecutor and unit tests.
Constraints: Hard-deletes item + chunks + vectors via MemoryForgetPort.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryScope
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.memory_forget.schema import TOOL_SPEC, MemoryForgetArgs


@runtime_checkable
class MemoryForgetPort(Protocol):
    """Structural DI port injected via ctx.extra['memory_port']."""

    async def forget(
        self,
        *,
        user_id: str,
        org_id: str | None,
        task_id: str,
        item_id: str,
        scope: MemoryScope,
    ) -> int: ...


class MemoryForgetTool(Tool):
    """Hard-delete a memory item and its associated vector chunks."""

    args_schema = MemoryForgetArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        parsed = self.validate_args(args)
        if not isinstance(parsed, MemoryForgetArgs):
            raise TypeError("Expected MemoryForgetArgs")
        port = ctx.extra.get("memory_port")
        if not isinstance(port, MemoryForgetPort):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="memory_port is not configured in ToolContext.extra",
                ),
            )
        try:
            deleted = await port.forget(
                user_id=str(ctx.user_id or ""),
                org_id=str(ctx.extra["org_id"]) if ctx.extra.get("org_id") else None,
                task_id=str(ctx.task_id),
                item_id=parsed.item_id,
                scope=parsed.scope,
            )
        except AppError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=exc.code, message=exc.message, retryable=exc.retryable
                ),
            )
        return ToolResult(
            ok=True, output={"deleted": deleted, "item_id": parsed.item_id}
        )


__all__ = ["MemoryForgetPort", "MemoryForgetTool"]
