"""ORM models for versioned organization policy DSL docs and canary events.

Callers: policy_doc_repo, API policy_docs router, Alembic 0032 migration.
Constraints: Portable across PostgreSQL and SQLite; org-scoped with version >= 1.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class OrgPolicyDocModel(UlidPkMixin, CreatedAtMixin, Base):
    """Versioned human-readable security policy document for an organization."""

    __tablename__ = "org_policy_docs"
    __table_args__ = (
        UniqueConstraint("org_id", "version", name="uq_org_policy_docs_org_version"),
        CheckConstraint("version >= 1", name="ck_org_policy_docs_version_positive"),
    )

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    source: Mapped[str] = mapped_column(Text, nullable=False)
    compiled_ref: Mapped[str] = mapped_column(
        String(512), nullable=False, default="", server_default=""
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="draft", server_default="draft"
    )
    created_by: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class CanaryEventModel(UlidPkMixin, Base):
    """Recorded alert when a decoy canary token, URL, file, or email is triggered."""

    __tablename__ = "canary_events"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    ref_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    sink: Mapped[str] = mapped_column(
        String(128), nullable=False, default="", server_default=""
    )
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )


__all__ = ["CanaryEventModel", "OrgPolicyDocModel"]
