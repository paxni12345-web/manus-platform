"""Unit tests for Thai-aware BM25Index."""

from __future__ import annotations

from packages.contracts.memory import MemoryScope
from packages.memory.retrieval.bm25 import BM25Document, BM25Index


def test_bm25_index_thai_search_and_owner_isolation() -> None:
    idx = BM25Index()
    idx.add(
        [
            BM25Document(
                id="d1",
                owner_id="u1",
                scope=MemoryScope.user,
                source_id="s1",
                text="นโยบายการเบิกค่าเดินทางสำหรับพนักงาน",
            ),
            BM25Document(
                id="d2",
                owner_id="u2",
                scope=MemoryScope.user,
                source_id="s2",
                text="นโยบายการเบิกค่าเดินทางของอีกองค์กร",
            ),
        ]
    )
    hits = idx.search(owner_id="u1", scope=MemoryScope.user, query="เบิกค่าเดินทาง", k=5)
    assert [h.document.id for h in hits] == ["d1"]
