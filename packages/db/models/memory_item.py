"""ORM model for long-term user/org/task memory items.

Callers: memory_repo, memory service, and Alembic migrations.
Constraints: Soft-deletable via deleted_at; expiry tracked via expires_at.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.memory import MemorySensitivity
from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class MemoryItemModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent memory fact, preference, or document summary."""

    __tablename__ = "memory_items"
    __table_args__ = (
        Index("ix_memory_items_owner_scope", "owner_id", "scope", "deleted_at"),
    )

    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    owner_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(
        String(255), nullable=False, default="", server_default=""
    )
    sensitivity: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=MemorySensitivity.internal.value,
        server_default=MemorySensitivity.internal.value,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["MemoryItemModel"]
