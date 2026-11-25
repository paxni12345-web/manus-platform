"""ORM model for inbound and outbound telephony call records."""

from __future__ import annotations

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class CallRecordModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persisted telephony call audit record and state."""

    __tablename__ = "call_records"

    user_id: Mapped[str | None] = mapped_column(ULID_TYPE, nullable=True, index=True)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    from_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    to_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="ringing")
    duration: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    recording_key: Mapped[str | None] = mapped_column(String(256), nullable=True)
    campaign_approved: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )


__all__ = ["CallRecordModel"]
