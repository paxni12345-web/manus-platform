"""ORM model for idempotent Stripe webhook event deduplication.

Callers: StripeEventRepository, StripeWebhookHandler, and Alembic migrations.
Constraints: Primary key is Stripe event ID (e.g., evt_...); atomic claim on insert.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.db.base import Base


class StripeEventModel(Base):
    """Deduplication log for received Stripe webhook events."""

    __tablename__ = "stripe_events"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


__all__ = ["StripeEventModel"]
