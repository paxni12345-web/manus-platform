"""Long-term memory items, hybrid retrieval queries, chunks, and citations.

Callers: packages/memory, db memory_repo/chunk_repo, API memory/knowledge routers.
Constraints: k is clamped to <= 20; expired items detected via expires_at <= now.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from packages.contracts.common import JsonDict, UlidStr, UtcDateTime, utc_now


class MemoryScope(StrEnum):
    """Visibility scope of a stored memory item."""

    user = "user"
    org = "org"
    task = "task"


class MemoryKind(StrEnum):
    """Semantic category of a stored memory item."""

    fact = "fact"
    preference = "preference"
    document = "document"


class MemorySensitivity(StrEnum):
    """Data classification sensitivity level for policy enforcement."""

    public = "public"
    internal = "internal"
    confidential = "confidential"
    restricted = "restricted"


class MemoryItem(BaseModel):
    """Persistent memory fact, preference, or document reference."""

    id: UlidStr
    scope: MemoryScope
    kind: MemoryKind
    text: str = Field(min_length=1)
    source: str = ""
    sensitivity: MemorySensitivity = MemorySensitivity.internal
    created_at: UtcDateTime
    expires_at: UtcDateTime | None = None

    def is_expired(self, now: datetime | None = None) -> bool:
        """Return True if expires_at is set and is at or before now."""
        if self.expires_at is None:
            return False
        ref = utc_now() if now is None else now
        return self.expires_at <= ref


class MemoryQuery(BaseModel):
    """Hybrid vector + BM25 search query with top-k clamped to 20."""

    text: str = Field(min_length=1)
    scope: MemoryScope | None = None
    k: int = Field(default=5, ge=1)
    filters: JsonDict = Field(default_factory=dict)

    @field_validator("k")
    @classmethod
    def _clamp_k(cls, value: int) -> int:
        return min(value, 20)


class Citation(BaseModel):
    """Source attribution for a retrieved memory or knowledge document chunk."""

    source_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    url: str | None = None
    path: str | None = None
    page: int | None = Field(default=None, ge=1)
    span: str | None = None


class RetrievedChunk(BaseModel):
    """Ranked retrieval chunk paired with its similarity score and citation."""

    text: str = Field(min_length=1)
    score: float = Field(ge=0.0)
    citation: Citation


__all__ = [
    "Citation",
    "MemoryItem",
    "MemoryKind",
    "MemoryQuery",
    "MemoryScope",
    "MemorySensitivity",
    "RetrievedChunk",
]
