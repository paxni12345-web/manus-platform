"""Hard-delete memory items, chunks, and vectors from VectorStore and BM25Index.

Callers: MemoryService, memory_forget tool, and PDPA retention jobs.
Constraints: Deletes across both dense VectorStore and BM25Index atomically.
"""

from __future__ import annotations

from packages.memory.retrieval.bm25 import BM25Index
from packages.memory.store.base import VectorStore


async def forget_memory_item(
    *,
    owner_id: str,
    item_id: str,
    store: VectorStore,
    bm25: BM25Index,
) -> int:
    """Hard-delete all chunks and vectors for (owner_id, item_id)."""
    vec_deleted = await store.delete_by_source(owner_id=owner_id, source_id=item_id)
    bm25_deleted = bm25.delete_by_source(owner_id=owner_id, source_id=item_id)
    return max(vec_deleted, bm25_deleted)


async def forget_all_for_owner(
    *,
    owner_id: str,
    store: VectorStore,
    bm25: BM25Index,
) -> int:
    """Hard-delete every memory vector and BM25 chunk owned by owner_id."""
    vec_deleted = await store.delete_by_owner(owner_id=owner_id)
    bm25_deleted = bm25.delete_by_owner(owner_id=owner_id)
    return max(vec_deleted, bm25_deleted)


__all__ = ["forget_all_for_owner", "forget_memory_item"]
