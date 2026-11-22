"""schedule_cancel tool using ToolContext DI (never imports packages/scheduler).

Callers: ToolCatalog/ToolExecutor and unit tests.
Constraints: Enforces ownership via ScheduleCancelPort.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.schedule_cancel.schema import TOOL_SPEC, ScheduleCancelArgs


@runtime_checkable
class ScheduleCancelPort(Protocol):
    """Structural DI port injected via ctx.extra['schedule_port']."""

    async def cancel_schedule(self, *, owner_id: str, schedule_id: str) -> None: ...


class ScheduleCancelTool(Tool):
    """Pause or cancel a user-owned scheduled task."""

    args_schema = ScheduleCancelArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        parsed = self.validate_args(args)
        if not isinstance(parsed, ScheduleCancelArgs):
            raise TypeError("Expected ScheduleCancelArgs")
        port = ctx.extra.get("schedule_port")
        if not isinstance(port, ScheduleCancelPort):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="schedule_port is not configured in ToolContext.extra",
                ),
            )
        try:
            await port.cancel_schedule(
                owner_id=str(ctx.user_id or ""),
                schedule_id=parsed.schedule_id,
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
            output={"cancelled": True, "schedule_id": parsed.schedule_id},
        )


__all__ = ["ScheduleCancelPort", "ScheduleCancelTool"]
