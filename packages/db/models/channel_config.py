"""ORM model for organization/user external channel configurations."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, TimestampMixin, UlidPkMixin


class ChannelConfigModel(UlidPkMixin, TimestampMixin, Base):
    """Persisted configuration for an external messaging channel."""

    __tablename__ = "channel_configs"
    __table_args__ = (
        UniqueConstraint("owner", "channel", name="uq_channel_configs_owner_channel"),
    )

    owner: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(32), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    credentials_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    settings: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )


__all__ = ["ChannelConfigModel"]
