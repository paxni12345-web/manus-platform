"""ORM model for encrypted user browser profile storage metadata.

Callers: profile_repo, browser profile vault, and worker profile sync.
Constraints: Actual cookies/localStorage live encrypted in S3 at storage_key.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, TimestampMixin, UlidPkMixin


class BrowserProfileModel(UlidPkMixin, TimestampMixin, Base):
    """Encrypted browser session profile metadata belonging to a user."""

    __tablename__ = "browser_profiles"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_browser_profiles_user_name"),
        Index("ix_browser_profiles_user_id", "user_id"),
    )

    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    key_id: Mapped[str] = mapped_column(String(64), nullable=False)


__all__ = ["BrowserProfileModel"]
