"""ORM model for uploaded knowledge base documents awaiting or ready for search.

Callers: document_repo, knowledge ingestion worker, and API knowledge router.
Constraints: status in queued|processing|ready|failed; chunk_count >= 0.
"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class DocumentModel(UlidPkMixin, CreatedAtMixin, Base):
    """Ingested knowledge base document metadata and processing status."""

    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_owner_status", "owner_type", "owner_id", "status"),
        CheckConstraint("chunk_count >= 0", name="ck_documents_chunk_count_non_neg"),
    )

    owner_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="user", server_default="user"
    )
    owner_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    mime: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="queued", server_default="queued"
    )
    chunk_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )


__all__ = ["DocumentModel"]
