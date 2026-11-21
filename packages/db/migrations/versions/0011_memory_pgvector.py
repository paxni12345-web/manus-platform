"""Create memory_items, documents, and memory_chunks with pgvector and GIN indexes.

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-21
"""

from __future__ import annotations

from typing import Any

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

_ULID = sa.String(26)


class _VectorType(sa.types.UserDefinedType[Any]):
    """PostgreSQL pgvector column type without requiring pgvector at import time."""

    cache_ok = True

    def __init__(self, dim: int = 1536) -> None:
        self.dim = dim

    def get_col_spec(self, **kw: Any) -> str:
        return f"vector({self.dim})"


class _TsvectorType(sa.types.UserDefinedType[Any]):
    """PostgreSQL TSVECTOR column type."""

    cache_ok = True

    def get_col_spec(self, **kw: Any) -> str:
        return "TSVECTOR"


_EMBEDDING = sa.JSON().with_variant(_VectorType(1536), "postgresql")
_TSVECTOR = sa.Text().with_variant(_TsvectorType(), "postgresql")


def upgrade() -> None:
    """Create pgvector extension (PG only) and memory/document tables."""
    is_pg = op.get_bind().dialect.name == "postgresql"
    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "memory_items",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("scope", sa.String(16), nullable=False),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("source", sa.String(255), nullable=False, server_default=""),
        sa.Column(
            "sensitivity", sa.String(32), nullable=False, server_default="internal"
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_memory_items_scope_owner",
        "memory_items",
        ["scope", "owner_id"],
    )
    op.create_index(
        "ix_memory_items_expires_at",
        "memory_items",
        ["expires_at"],
    )

    op.create_table(
        "documents",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column("owner_type", sa.String(16), nullable=False, server_default="user"),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("mime", sa.String(128), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="queued"),
        sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("chunk_count >= 0", name="ck_documents_chunk_count_non_neg"),
    )
    op.create_index(
        "ix_documents_owner_status",
        "documents",
        ["owner_type", "owner_id", "status"],
    )

    op.create_table(
        "memory_chunks",
        sa.Column("id", _ULID, primary_key=True),
        sa.Column(
            "item_id",
            _ULID,
            sa.ForeignKey("memory_items.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "document_id",
            _ULID,
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("owner_id", _ULID, nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", _EMBEDDING, nullable=True),
        sa.Column("tsv", _TSVECTOR, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "item_id IS NOT NULL OR document_id IS NOT NULL",
            name="ck_memory_chunks_parent_present",
        ),
    )
    op.create_index("ix_memory_chunks_item_id", "memory_chunks", ["item_id"])
    op.create_index("ix_memory_chunks_document_id", "memory_chunks", ["document_id"])
    op.create_index("ix_memory_chunks_owner_id", "memory_chunks", ["owner_id"])

    if is_pg:
        op.execute(
            "CREATE INDEX ix_memory_chunks_embedding_hnsw "
            "ON memory_chunks USING hnsw (embedding vector_cosine_ops)"
        )
        op.execute(
            "CREATE INDEX ix_memory_chunks_tsv_gin ON memory_chunks USING gin (tsv)"
        )


def downgrade() -> None:
    """Drop memory_chunks, documents, and memory_items (keeps shared vector ext)."""
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_memory_chunks_tsv_gin")
        op.execute("DROP INDEX IF EXISTS ix_memory_chunks_embedding_hnsw")
    op.drop_index("ix_memory_chunks_owner_id", table_name="memory_chunks")
    op.drop_index("ix_memory_chunks_document_id", table_name="memory_chunks")
    op.drop_index("ix_memory_chunks_item_id", table_name="memory_chunks")
    op.drop_table("memory_chunks")

    op.drop_index("ix_documents_owner_status", table_name="documents")
    op.drop_table("documents")

    op.drop_index("ix_memory_items_expires_at", table_name="memory_items")
    op.drop_index("ix_memory_items_scope_owner", table_name="memory_items")
    op.drop_table("memory_items")
