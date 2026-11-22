"""Unit tests for ScheduleListTool."""

from __future__ import annotations

from packages.contracts.common import new_task_id, new_ulid, new_user_id
from packages.contracts.schedule import Schedule, ScheduleKind
from packages.tools.base import ToolContext
from packages.tools.schedule_list import ScheduleListTool


class _FakeListPort:
    async def list_schedules(
        self, *, owner_id: str, include_disabled: bool = False
    ) -> list[Schedule]:
        _ = include_disabled
        return [
            Schedule(
                id=new_ulid(),
                owner_id=owner_id,
                prompt="Daily check",
                kind=ScheduleKind.interval,
                expr="10m",
            )
        ]


async def test_schedule_list_returns_owner_schedules() -> None:
    tool = ScheduleListTool()
    uid = new_user_id()
    res = await tool.run(
        {},
        ToolContext(
            task_id=new_task_id(),
            user_id=uid,
            extra={"schedule_port": _FakeListPort()},
        ),
    )
    assert res.ok is True
    assert isinstance(res.output, dict)
    assert len(res.output["schedules"]) == 1
