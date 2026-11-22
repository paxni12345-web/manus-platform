"""Unit tests for ScheduleCancelTool."""

from __future__ import annotations

from packages.contracts.common import new_task_id, new_user_id
from packages.contracts.errors import AppError, ErrorCode
from packages.tools.base import ToolContext
from packages.tools.schedule_cancel import ScheduleCancelTool


class _FakeCancelPort:
    def __init__(self, owner: str) -> None:
        self._owner = owner

    async def cancel_schedule(self, *, owner_id: str, schedule_id: str) -> None:
        _ = schedule_id
        if owner_id != self._owner:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Not found")


async def test_schedule_cancel_enforces_ownership() -> None:
    tool = ScheduleCancelTool()
    owner = new_user_id()
    port = _FakeCancelPort(owner=str(owner))

    ok_res = await tool.run(
        {"schedule_id": "s1"},
        ToolContext(
            task_id=new_task_id(), user_id=owner, extra={"schedule_port": port}
        ),
    )
    assert ok_res.ok is True

    other_res = await tool.run(
        {"schedule_id": "s1"},
        ToolContext(
            task_id=new_task_id(),
            user_id=new_user_id(),
            extra={"schedule_port": port},
        ),
    )
    assert other_res.ok is False
    assert other_res.error is not None
    assert other_res.error.code == ErrorCode.NOT_FOUND_TASK
