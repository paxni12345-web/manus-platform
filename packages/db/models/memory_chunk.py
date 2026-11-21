"""ORM model for hybrid vector + BM25 searchable memory/document chunks.

Callers: chunk_repo, memory/knowledge retrieval, and Alembic migrations.
Constraints: SQLite-compatible variant for embedding/tsv; FK cascades on delete.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, Index, Integer, Text
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    UlidPkMixin,
)


class MemoryChunkModel(UlidPkMixin, CreatedAtMixin, Base):
    """Chunked text with optional embedding vector and full-text tsvector."""

    __tablename__ = "memory_chunks"
    __table_args__ = (
        Index("ix_memory_chunks_owner_doc", "owner_id", "document_id"),
        Index("ix_memory_chunks_owner_item", "owner_id", "item_id"),
    )

    owner_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    item_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("memory_items.id", ondelete="CASCADE"),
        nullable=True,
    )
    document_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True,
    )
    ordinal: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(JSONB_VARIANT, nullable=True)
    tsv: Mapped[str | None] = mapped_column(
        Text().with_variant(TSVECTOR(), "postgresql"), nullable=True
    )


__all__ = ["MemoryChunkModel"]
