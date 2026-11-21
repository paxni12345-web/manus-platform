"""Unit tests for hard-deleting memory items and vectors."""

from __future__ import annotations

from packages.contracts.memory import MemoryScope
from packages.memory.retrieval.bm25 import BM25Document, BM25Index
from packages.memory.store.base import VectorRecord
from packages.memory.store.fake import FakeVectorStore
from packages.memory.user_memory.forget import forget_all_for_owner, forget_memory_item


async def test_forget_removes_from_both_vector_store_and_bm25() -> None:
    store = FakeVectorStore()
    bm25 = BM25Index()
    await store.upsert(
        [
            VectorRecord(
                id="c1",
                owner_id="u1",
                scope=MemoryScope.user,
                source_id="m1",
                text="fact one",
                embedding=[1.0, 0.0],
            )
        ]
    )
    bm25.add(
        [
            BM25Document(
                id="c1",
                owner_id="u1",
                scope=MemoryScope.user,
                source_id="m1",
                text="fact one",
            )
        ]
    )

    removed = await forget_memory_item(
        owner_id="u1", item_id="m1", store=store, bm25=bm25
    )
    assert removed == 1
    assert (
        await store.search(
            owner_id="u1", scope=MemoryScope.user, query_embedding=[1.0, 0.0]
        )
        == []
    )
    assert bm25.search(owner_id="u1", scope=MemoryScope.user, query="fact") == []
    assert await forget_all_for_owner(owner_id="u1", store=store, bm25=bm25) == 0
