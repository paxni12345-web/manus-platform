"""Async repository for hybrid vector + keyword memory/document chunks.

Callers: Memory retrieval, knowledge ingestion worker, and UnitOfWork.
Constraints: Every search strictly filters by owner_id; portable across SQLite/PG.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.db.models.memory_chunk import MemoryChunkModel
from packages.db.repositories.base import BaseRepo


@dataclass(frozen=True, slots=True)
class ChunkHit:
    """Scored chunk match returned by vector or keyword search."""

    chunk: MemoryChunkModel
    score: float


def _cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class ChunkRepository(BaseRepo[MemoryChunkModel]):
    """Repository for bulk chunk insertion and owner-isolated hybrid search."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, MemoryChunkModel)

    async def bulk_insert(
        self, chunks: Sequence[dict[str, Any]]
    ) -> list[MemoryChunkModel]:
        """Insert multiple memory/document chunks in a single flush."""
        rows: list[MemoryChunkModel] = []
        for spec in chunks:
            row = MemoryChunkModel(
                id=str(spec.get("id") or new_ulid()),
                owner_id=str(spec["owner_id"]),
                item_id=str(spec["item_id"]) if spec.get("item_id") else None,
                document_id=(
                    str(spec["document_id"]) if spec.get("document_id") else None
                ),
                ordinal=int(spec.get("ordinal", 0)),
                text=str(spec["text"]),
                embedding=spec.get("embedding"),
                tsv=str(spec["tsv"]) if spec.get("tsv") is not None else None,
            )
            self.session.add(row)
            rows.append(row)
        await self.session.flush()
        return rows

    async def vector_search(
        self,
        *,
        owner_id: str,
        query_embedding: Sequence[float],
        k: int = 10,
        item_id: str | None = None,
        document_id: str | None = None,
    ) -> list[ChunkHit]:
        """Return top-k chunks for owner_id ordered by cosine similarity."""
        stmt = select(MemoryChunkModel).where(
            MemoryChunkModel.owner_id == owner_id,
            MemoryChunkModel.embedding.is_not(None),
        )
        if item_id is not None:
            stmt = stmt.where(MemoryChunkModel.item_id == item_id)
        if document_id is not None:
            stmt = stmt.where(MemoryChunkModel.document_id == document_id)

        candidates = list((await self.session.scalars(stmt)).all())
        scored = [
            ChunkHit(chunk=c, score=_cosine_similarity(query_embedding, c.embedding))
            for c in candidates
            if c.embedding is not None
        ]
        scored.sort(key=lambda h: h.score, reverse=True)
        return scored[: max(1, k)]

    async def keyword_search(
        self,
        *,
        owner_id: str,
        query: str,
        k: int = 10,
    ) -> list[ChunkHit]:
        """Return top-k chunks for owner_id matching query tokens."""
        tokens = [t.lower() for t in query.split() if t.strip()]
        if not tokens:
            return []
        stmt = select(MemoryChunkModel).where(MemoryChunkModel.owner_id == owner_id)
        candidates = list((await self.session.scalars(stmt)).all())
        hits: list[ChunkHit] = []
        for chunk in candidates:
            hay = chunk.text.lower()
            matches = sum(1 for tok in tokens if tok in hay)
            if matches > 0:
                hits.append(ChunkHit(chunk=chunk, score=matches / len(tokens)))
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[: max(1, k)]


__all__ = ["ChunkHit", "ChunkRepository"]
