"""ORM model for revocable, expirable public task replay share links.

Callers: share_repo, API share router, and Alembic migrations.
Constraints: Stores SHA-256 token_hash only; never plaintext share token.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class ShareLinkModel(UlidPkMixin, CreatedAtMixin, Base):
    """Public read-only replay link bound to a task with expiry and revocation."""

    __tablename__ = "share_links"
    __table_args__ = (Index("ix_share_links_task_id", "task_id"),)

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(
        String(128), nullable=False, unique=True, index=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )


__all__ = ["ShareLinkModel"]
