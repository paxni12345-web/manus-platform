"""ORM model for authenticated platform users and tenant preferences.

Callers: user_repo, task_repo, auth/quota services, and Alembic migrations.
Constraints: Email is globally unique; default UI locale is 'th'.
"""

from __future__ import annotations

from sqlalchemy import Boolean, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import Base, TimestampMixin, UlidPkMixin


class UserModel(UlidPkMixin, TimestampMixin, Base):
    """Persistent user account record supporting OAuth PKCE and multi-tenant quotas."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint(
            "oauth_provider", "oauth_subject", name="uq_users_oauth_identity"
        ),
    )

    email: Mapped[str] = mapped_column(
        String(320), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    plan_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="free",
        server_default="free",
    )
    locale: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
        default="th",
        server_default="th",
    )
    role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="user",
        server_default="user",
    )
    oauth_provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    oauth_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    default_org_id: Mapped[str | None] = mapped_column(String(26), nullable=True)
    consent_analytics: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    consent_trajectory: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )


__all__ = ["UserModel"]
