"""memory_save tool using ToolContext DI (never imports packages/memory directly).

Callers: ToolCatalog/ToolExecutor and unit tests.
Constraints: Enforces policy via injected MemorySavePort.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryItem, MemoryKind, MemoryScope
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.memory_save.schema import TOOL_SPEC, MemorySaveArgs


@runtime_checkable
class MemorySavePort(Protocol):
    """Structural DI port injected via ctx.extra['memory_port']."""

    async def save(
        self,
        *,
        user_id: str,
        org_id: str | None,
        task_id: str,
        text: str,
        scope: MemoryScope,
        kind: MemoryKind,
    ) -> MemoryItem: ...


class MemorySaveTool(Tool):
    """Persist a user-stated fact or preference through memory policy."""

    args_schema = MemorySaveArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        parsed = self.validate_args(args)
        if not isinstance(parsed, MemorySaveArgs):
            raise TypeError("Expected MemorySaveArgs")
        port = ctx.extra.get("memory_port")
        if not isinstance(port, MemorySavePort):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="memory_port is not configured in ToolContext.extra",
                ),
            )
        try:
            item = await port.save(
                user_id=str(ctx.user_id or ""),
                org_id=str(ctx.extra["org_id"]) if ctx.extra.get("org_id") else None,
                task_id=str(ctx.task_id),
                text=parsed.text,
                scope=parsed.scope,
                kind=parsed.kind,
            )
        except AppError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=exc.code, message=exc.message, retryable=exc.retryable
                ),
            )
        return ToolResult(
            ok=True,
            output={"id": item.id, "scope": item.scope.value, "kind": item.kind.value},
        )


__all__ = ["MemorySavePort", "MemorySaveTool"]
