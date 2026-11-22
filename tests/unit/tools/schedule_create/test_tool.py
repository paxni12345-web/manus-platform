"""Unit tests for ScheduleCreateTool."""

from __future__ import annotations

from packages.contracts.common import new_task_id, new_ulid, new_user_id
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.schedule import Schedule, ScheduleKind
from packages.tools.base import ToolContext
from packages.tools.schedule_create import ScheduleCreateTool


class _FakeScheduleCreatePort:
    async def preview_next_runs(
        self, *, kind: ScheduleKind, expr: str, timezone: str, count: int = 5
    ) -> list[str]:
        _ = (kind, timezone, count)
        if expr == "bad":
            raise AppError(ErrorCode.SCHEDULE_INVALID_EXPR, "Bad expr")
        return ["2026-11-22T09:00:00Z"]

    async def create_schedule(
        self,
        *,
        owner_id: str,
        title: str,
        prompt: str,
        kind: ScheduleKind,
        expr: str,
        timezone: str,
    ) -> Schedule:
        _ = title
        return Schedule(
            id=new_ulid(),
            owner_id=owner_id,
            prompt=prompt,
            kind=kind,
            expr=expr,
            timezone=timezone,
        )


async def test_schedule_create_requires_approval_then_creates() -> None:
    tool = ScheduleCreateTool()
    port = _FakeScheduleCreatePort()
    uid = new_user_id()
    args = {
        "title": "Daily Digest",
        "prompt": "Summarize AI news",
        "kind": "cron",
        "expr": "0 9 * * *",
    }

    paused = await tool.run(
        args,
        ToolContext(task_id=new_task_id(), user_id=uid, extra={"schedule_port": port}),
    )
    assert paused.ok is True
    assert paused.pause_signal is not None
    assert paused.pause_signal.reason == "approval_required"

    approved = await tool.run(
        args,
        ToolContext(
            task_id=new_task_id(),
            user_id=uid,
            extra={"schedule_port": port, "schedule_approved": True},
        ),
    )
    assert approved.ok is True
    assert isinstance(approved.output, dict)
    assert "schedule_id" in approved.output

    bad = await tool.run(
        {**args, "expr": "bad"},
        ToolContext(task_id=new_task_id(), user_id=uid, extra={"schedule_port": port}),
    )
    assert bad.ok is False
    assert bad.error is not None
    assert bad.error.code == ErrorCode.SCHEDULE_INVALID_EXPR
