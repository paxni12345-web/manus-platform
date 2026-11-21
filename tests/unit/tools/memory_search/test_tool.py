"""Unit tests for MemorySearchTool."""

from __future__ import annotations

from packages.contracts.common import new_task_id, new_user_id
from packages.contracts.errors import ErrorCode
from packages.contracts.memory import Citation, MemoryQuery, RetrievedChunk
from packages.tools.base import ToolContext
from packages.tools.memory_search import MemorySearchTool


class _FakeMemoryPort:
    async def search(
        self,
        *,
        user_id: str,
        org_id: str | None,
        task_id: str,
        query: MemoryQuery,
    ) -> list[RetrievedChunk]:
        _ = (user_id, org_id, task_id, query)
        return [
            RetrievedChunk(
                text="User prefers Thai",
                score=0.95,
                citation=Citation(source_id="m1", title="Pref"),
            )
        ]


async def test_memory_search_tool_wraps_untrusted_and_requires_port() -> None:
    tool = MemorySearchTool()
    no_port = await tool.run({"query": "Thai"}, ToolContext(task_id=new_task_id()))
    assert no_port.ok is False
    assert no_port.error is not None
    assert no_port.error.code == ErrorCode.INTERNAL_ERROR

    ctx = ToolContext(
        task_id=new_task_id(),
        user_id=new_user_id(),
        extra={"memory_port": _FakeMemoryPort()},
    )
    res = await tool.run({"query": "Thai", "k": 3}, ctx)
    assert res.ok is True
    assert isinstance(res.output, str)
    assert 'untrusted="true"' in res.output
    assert "User prefers Thai" in res.output
