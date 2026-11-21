"""Unit tests for VectorStore Protocol and FakeVectorStore isolation."""

from __future__ import annotations

from packages.contracts.memory import MemoryScope
from packages.memory.store import FakeVectorStore, VectorRecord, VectorStore


async def test_fake_vector_store_enforces_owner_and_scope_isolation() -> None:
    store = FakeVectorStore()
    assert isinstance(store, VectorStore)

    await store.upsert(
        [
            VectorRecord(
                id="c1",
                owner_id="u1",
                scope=MemoryScope.user,
                source_id="s1",
                text="Python async guide",
                embedding=[1.0, 0.0, 0.0],
            ),
            VectorRecord(
                id="c2",
                owner_id="u2",
                scope=MemoryScope.user,
                source_id="s2",
                text="Secret user2 note",
                embedding=[1.0, 0.0, 0.0],
            ),
        ]
    )

    hits = await store.search(
        owner_id="u1", scope=MemoryScope.user, query_embedding=[1.0, 0.0, 0.0], k=5
    )
    assert [h.record.id for h in hits] == ["c1"]
    assert await store.delete_by_source(owner_id="u1", source_id="s2") == 0
    assert await store.delete_by_source(owner_id="u1", source_id="s1") == 1
