"""Vector store abstraction and implementations for memory/knowledge retrieval."""

from __future__ import annotations

from packages.memory.store.base import VectorRecord, VectorSearchHit, VectorStore
from packages.memory.store.fake import FakeVectorStore
from packages.memory.store.pgvector import PgVectorStore

__all__ = [
    "FakeVectorStore",
    "PgVectorStore",
    "VectorRecord",
    "VectorSearchHit",
    "VectorStore",
]
