"""ORM model for event-driven task triggers (webhook, email, connector_event).

Callers: trigger_repo, trigger worker/webhook handler, and API triggers router.
Constraints: Stores secret_hash (never plaintext); filter stored as JSONB.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class TriggerModel(UlidPkMixin, CreatedAtMixin, Base):
    """Event-driven trigger configuration that spawns tasks when matched."""

    __tablename__ = "triggers"
    __table_args__ = (
        Index("ix_triggers_owner_enabled", "owner_type", "owner_id", "enabled"),
    )

    owner_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="user", server_default="user"
    )
    owner_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    secret_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    filter: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    prompt_template: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    last_fired_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["TriggerModel"]
