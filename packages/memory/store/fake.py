"""In-memory VectorStore implementation for deterministic unit testing.

Callers: Memory unit tests and offline evaluation harnesses.
Constraints: Strictly enforces owner_id and scope isolation on search and delete.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from packages.contracts.common import JsonDict
from packages.contracts.memory import MemoryScope
from packages.memory.store.base import VectorRecord, VectorSearchHit


def _cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class FakeVectorStore:
    """In-memory cosine-similarity VectorStore for tests."""

    def __init__(self) -> None:
        self._records: dict[str, VectorRecord] = {}

    async def upsert(self, records: Sequence[VectorRecord]) -> int:
        for rec in records:
            self._records[rec.id] = rec
        return len(records)

    async def search(
        self,
        *,
        owner_id: str,
        scope: MemoryScope | None,
        query_embedding: Sequence[float],
        k: int = 5,
        filters: JsonDict | None = None,
    ) -> list[VectorSearchHit]:
        hits: list[VectorSearchHit] = []
        for rec in self._records.values():
            if rec.owner_id != owner_id:
                continue
            if scope is not None and rec.scope != scope:
                continue
            if filters and any(
                rec.metadata.get(fk) != fv for fk, fv in filters.items()
            ):
                continue
            score = max(0.0, _cosine_similarity(query_embedding, rec.embedding))
            hits.append(VectorSearchHit(record=rec, score=score))
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[: max(1, k)]

    async def delete_by_source(self, *, owner_id: str, source_id: str) -> int:
        to_del = [
            rid
            for rid, rec in self._records.items()
            if rec.owner_id == owner_id and rec.source_id == source_id
        ]
        for rid in to_del:
            del self._records[rid]
        return len(to_del)

    async def delete_by_owner(self, *, owner_id: str) -> int:
        to_del = [rid for rid, rec in self._records.items() if rec.owner_id == owner_id]
        for rid in to_del:
            del self._records[rid]
        return len(to_del)


__all__ = ["FakeVectorStore"]
