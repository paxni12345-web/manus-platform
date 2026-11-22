"""ORM model for hashed external channel user identities."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.db.base import ULID_TYPE, Base, UlidPkMixin


class ExternalIdentityModel(UlidPkMixin, Base):
    """Maps a SHA-256 hashed external account ID to an internal user_id."""

    __tablename__ = "external_identities"
    __table_args__ = (
        UniqueConstraint(
            "channel",
            "external_id_hash",
            name="uq_external_identities_channel_hash",
        ),
    )

    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    external_id_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    linked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )


__all__ = ["ExternalIdentityModel"]
