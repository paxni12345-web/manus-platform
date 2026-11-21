"""VectorStore Protocol and record/hit data models.

Callers: FakeVectorStore, PgVectorStore, ingestion pipeline, and hybrid retriever.
Constraints: Every upsert/search/delete is scoped by owner_id and scope.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field

from packages.contracts.common import JsonDict
from packages.contracts.memory import MemoryScope


class VectorRecord(BaseModel):
    """Single embedded chunk stored in a VectorStore."""

    id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    scope: MemoryScope
    source_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    embedding: list[float] = Field(min_length=1)
    metadata: JsonDict = Field(default_factory=dict)


class VectorSearchHit(BaseModel):
    """Ranked dense vector search hit."""

    record: VectorRecord
    score: float


@runtime_checkable
class VectorStore(Protocol):
    """Dependency-inversion port for dense vector storage and similarity search."""

    async def upsert(self, records: Sequence[VectorRecord]) -> int:
        """Insert or update vector records and return count written."""

    async def search(
        self,
        *,
        owner_id: str,
        scope: MemoryScope | None,
        query_embedding: Sequence[float],
        k: int = 5,
        filters: JsonDict | None = None,
    ) -> list[VectorSearchHit]:
        """Return top-k nearest neighbors strictly filtered by owner_id (and scope)."""

    async def delete_by_source(self, *, owner_id: str, source_id: str) -> int:
        """Delete all vectors belonging to owner_id and source_id."""

    async def delete_by_owner(self, *, owner_id: str) -> int:
        """Delete all vectors belonging to owner_id."""


__all__ = ["VectorRecord", "VectorSearchHit", "VectorStore"]
