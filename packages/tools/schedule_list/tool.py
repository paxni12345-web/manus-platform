"""schedule_list tool using ToolContext DI (never imports packages/scheduler).

Callers: ToolCatalog/ToolExecutor and unit tests.
Constraints: Returns only schedules owned by ctx.user_id.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.schedule import Schedule
from packages.contracts.tool import ToolError, ToolResult, ToolSpec
from packages.tools.base import Tool, ToolContext
from packages.tools.schedule_list.schema import TOOL_SPEC, ScheduleListArgs


@runtime_checkable
class ScheduleListPort(Protocol):
    """Structural DI port injected via ctx.extra['schedule_port']."""

    async def list_schedules(
        self, *, owner_id: str, include_disabled: bool = False
    ) -> list[Schedule]: ...


class ScheduleListTool(Tool):
    """List scheduled tasks owned by the current user."""

    args_schema = ScheduleListArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        parsed = self.validate_args(args)
        if not isinstance(parsed, ScheduleListArgs):
            raise TypeError("Expected ScheduleListArgs")
        port = ctx.extra.get("schedule_port")
        if not isinstance(port, ScheduleListPort):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="schedule_port is not configured in ToolContext.extra",
                ),
            )
        try:
            items = await port.list_schedules(
                owner_id=str(ctx.user_id or ""),
                include_disabled=parsed.include_disabled,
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
            output={"schedules": [s.model_dump(mode="json") for s in items]},
        )


__all__ = ["ScheduleListPort", "ScheduleListTool"]
