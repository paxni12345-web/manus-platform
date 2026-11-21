"""Unit tests for MemorySaveTool."""

from __future__ import annotations

from packages.contracts.common import new_task_id, new_ulid, new_user_id, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryItem, MemoryKind, MemoryScope
from packages.tools.base import ToolContext
from packages.tools.memory_save import MemorySaveTool


class _FakeSavePort:
    async def save(
        self,
        *,
        user_id: str,
        org_id: str | None,
        task_id: str,
        text: str,
        scope: MemoryScope,
        kind: MemoryKind,
    ) -> MemoryItem:
        _ = (user_id, org_id, task_id)
        if "sk-" in text:
            raise AppError(ErrorCode.MEMORY_POLICY_FORBIDDEN, "Blocked secret")
        return MemoryItem(
            id=new_ulid(), scope=scope, kind=kind, text=text, created_at=utc_now()
        )


async def test_memory_save_tool_saves_and_surfaces_policy_errors() -> None:
    tool = MemorySaveTool()
    ctx = ToolContext(
        task_id=new_task_id(),
        user_id=new_user_id(),
        extra={"memory_port": _FakeSavePort()},
    )
    ok_res = await tool.run({"text": "Prefers CSV output", "kind": "preference"}, ctx)
    assert ok_res.ok is True
    assert isinstance(ok_res.output, dict)
    assert ok_res.output["kind"] == "preference"

    err_res = await tool.run({"text": "sk-secret123456"}, ctx)
    assert err_res.ok is False
    assert err_res.error is not None
    assert err_res.error.code == ErrorCode.MEMORY_POLICY_FORBIDDEN
