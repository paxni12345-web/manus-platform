"""Unit tests for MemoryForgetTool."""

from __future__ import annotations

from packages.contracts.common import new_task_id, new_user_id
from packages.contracts.memory import MemoryScope
from packages.tools.base import ToolContext
from packages.tools.memory_forget import MemoryForgetTool


class _FakeForgetPort:
    async def forget(
        self,
        *,
        user_id: str,
        org_id: str | None,
        task_id: str,
        item_id: str,
        scope: MemoryScope,
    ) -> int:
        _ = (user_id, org_id, task_id, item_id, scope)
        return 1


async def test_memory_forget_tool_deletes_item() -> None:
    tool = MemoryForgetTool()
    ctx = ToolContext(
        task_id=new_task_id(),
        user_id=new_user_id(),
        extra={"memory_port": _FakeForgetPort()},
    )
    res = await tool.run({"item_id": "mem-1", "scope": "user"}, ctx)
    assert res.ok is True
    assert res.output == {"deleted": 1, "item_id": "mem-1"}
