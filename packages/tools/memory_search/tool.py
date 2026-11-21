"""memory_search tool using ToolContext DI (never imports packages/memory directly).

Callers: ToolCatalog/ToolExecutor and unit tests.
Constraints: Wraps returned snippets with wrap_untrusted; preserves citations.
"""

from __future__ import annotations

import json
from typing import Any, Protocol, runtime_checkable

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryQuery, RetrievedChunk
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.security.untrusted_wrapper import wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.memory_search.schema import TOOL_SPEC, MemorySearchArgs


@runtime_checkable
class MemorySearchPort(Protocol):
    """Structural DI port injected via ctx.extra['memory_service']."""

    async def search(
        self,
        *,
        user_id: str,
        org_id: str | None,
        task_id: str,
        query: MemoryQuery,
    ) -> list[RetrievedChunk]: ...


class MemorySearchTool(Tool):
    """Search user/org/task memory with citations and untrusted wrapping."""

    args_schema = MemorySearchArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        parsed = self.validate_args(args)
        if not isinstance(parsed, MemorySearchArgs):
            raise TypeError("Expected MemorySearchArgs")
        port = ctx.extra.get("memory_port")
        if not isinstance(port, MemorySearchPort):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="memory_port is not configured in ToolContext.extra",
                ),
            )
        try:
            hits = await port.search(
                user_id=str(ctx.user_id or ""),
                org_id=str(ctx.extra["org_id"]) if ctx.extra.get("org_id") else None,
                task_id=str(ctx.task_id),
                query=MemoryQuery(text=parsed.query, scope=parsed.scope, k=parsed.k),
            )
        except AppError as exc:
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=exc.code, message=exc.message, retryable=exc.retryable
                ),
            )
        payload = json.dumps(
            [
                {
                    "text": h.text,
                    "score": h.score,
                    "citation": h.citation.model_dump(mode="json"),
                }
                for h in hits
            ],
            ensure_ascii=False,
        )
        return ToolResult(
            ok=True, output=wrap_untrusted(payload, source="memory_search")
        )


__all__ = ["MemorySearchPort", "MemorySearchTool"]
