"""schedule_create tool using ToolContext DI (never imports packages/scheduler).

Callers: ToolCatalog/ToolExecutor and unit tests.
Constraints: Requires approval; shows next 5 run timestamps on approval prompt.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.schedule import Schedule, ScheduleKind
from packages.contracts.tool import (
    PauseSignal,
    RiskLevel,
    ToolError,
    ToolResult,
    ToolSpec,
)
from packages.tools.base import Tool, ToolContext
from packages.tools.schedule_create.schema import TOOL_SPEC, ScheduleCreateArgs


@runtime_checkable
class ScheduleCreatePort(Protocol):
    """Structural DI port injected via ctx.extra['schedule_port']."""

    async def preview_next_runs(
        self, *, kind: ScheduleKind, expr: str, timezone: str, count: int = 5
    ) -> list[str]: ...

    async def create_schedule(
        self,
        *,
        owner_id: str,
        title: str,
        prompt: str,
        kind: ScheduleKind,
        expr: str,
        timezone: str,
    ) -> Schedule: ...


class ScheduleCreateTool(Tool):
    """Create a recurring or one-time schedule after user approval."""

    args_schema = ScheduleCreateArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult:
        parsed = self.validate_args(args)
        if not isinstance(parsed, ScheduleCreateArgs):
            raise TypeError("Expected ScheduleCreateArgs")
        port = ctx.extra.get("schedule_port")
        if not isinstance(port, ScheduleCreatePort):
            return ToolResult(
                ok=False,
                error=ToolError(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="schedule_port is not configured in ToolContext.extra",
                ),
            )
        try:
            upcoming = await port.preview_next_runs(
                kind=parsed.kind,
                expr=parsed.expr,
                timezone=parsed.timezone,
                count=5,
            )
            if not ctx.extra.get("schedule_approved"):
                return ToolResult(
                    ok=True,
                    output={"preview_runs": upcoming},
                    pause_signal=PauseSignal(
                        reason="approval_required",
                        action=f"Create schedule {parsed.title!r} ({parsed.expr})",
                        risk=RiskLevel.high,
                    ),
                )
            sched = await port.create_schedule(
                owner_id=str(ctx.user_id or ""),
                title=parsed.title,
                prompt=parsed.prompt,
                kind=parsed.kind,
                expr=parsed.expr,
                timezone=parsed.timezone,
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
            output={"schedule_id": sched.id, "next_runs": upcoming},
        )


__all__ = ["ScheduleCreatePort", "ScheduleCreateTool"]
