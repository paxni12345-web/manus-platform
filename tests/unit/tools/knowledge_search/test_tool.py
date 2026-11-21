"""Unit tests for KnowledgeSearchTool."""

from __future__ import annotations

from packages.contracts.common import new_task_id, new_user_id
from packages.contracts.memory import Citation, MemoryQuery, RetrievedChunk
from packages.tools.base import ToolContext
from packages.tools.knowledge_search import KnowledgeSearchTool


class _FakeKnowledgePort:
    def __init__(self) -> None:
        self.last_query: MemoryQuery | None = None

    async def search(
        self,
        *,
        user_id: str,
        org_id: str | None,
        task_id: str,
        query: MemoryQuery,
    ) -> list[RetrievedChunk]:
        _ = (user_id, org_id, task_id)
        self.last_query = query
        return [
            RetrievedChunk(
                text="Section 2: Travel reimbursement cap is 2,000 THB.",
                score=0.91,
                citation=Citation(source_id="doc-42", title="Handbook", page=2),
            )
        ]


async def test_knowledge_search_tool_returns_cited_untrusted_output() -> None:
    port = _FakeKnowledgePort()
    tool = KnowledgeSearchTool()
    ctx = ToolContext(
        task_id=new_task_id(),
        user_id=new_user_id(),
        extra={"knowledge_port": port},
    )
    res = await tool.run({"query": "travel cap", "document_id": "doc-42"}, ctx)
    assert res.ok is True
    assert port.last_query is not None
    assert port.last_query.filters == {"source_id": "doc-42"}
    assert isinstance(res.output, str)
    assert 'untrusted="true"' in res.output
    assert '"page": 2' in res.output
