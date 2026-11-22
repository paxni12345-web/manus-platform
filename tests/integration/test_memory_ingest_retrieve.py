"""Integration test: document ingestion -> chunking -> hybrid retrieval + citations."""

from __future__ import annotations

import pytest

from packages.contracts.memory import MemoryQuery, MemoryScope
from packages.memory import MemoryService, ScopeContext


@pytest.mark.integration
async def test_memory_ingest_and_hybrid_retrieve_with_citations() -> None:
    svc = MemoryService()
    ctx = ScopeContext(user_id="user-int-1")

    doc_bytes = (
        b"# Travel Policy\n\n"
        b"Hotel reimbursement is capped at 3000 THB per night.\n\n"
        b"## Meals\n\nDaily meal allowance is 800 THB."
    )
    res = await svc.ingest_document(
        ctx,
        document_id="doc-travel-1",
        scope=MemoryScope.user,
        title="Travel Policy",
        data=doc_bytes,
        mime_type="text/markdown",
        filename="travel.md",
    )
    assert res.chunk_count >= 2

    hits = await svc.search_memory(
        ctx,
        query=MemoryQuery(text="Hotel reimbursement cap", scope=MemoryScope.user, k=3),
    )
    assert len(hits) >= 1
    assert hits[0].citation.source_id == "doc-travel-1"
    assert hits[0].citation.title == "Travel Policy"
