"""ORM model for pending organization email invitations.

Callers: org_repo, API invitations router, and Alembic migrations.
Constraints: Stores SHA-256 token_hash only; never plaintext invite token.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.org import Role
from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class InvitationModel(UlidPkMixin, CreatedAtMixin, Base):
    """Expirable invitation to join an organization."""

    __tablename__ = "invitations"
    __table_args__ = (Index("ix_invitations_org_email", "org_id", "email"),)

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    role: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=Role.member.value,
        server_default=Role.member.value,
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["InvitationModel"]
