"""ORM model for outbound webhook delivery attempts and retry scheduling.

Callers: webhook_repo, webhook delivery worker, and API webhook_endpoints router.
Constraints: FK cascades from webhook_endpoints; indexed by (status, next_retry_at).
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.webhook_out import DeliveryStatus
from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class WebhookDeliveryModel(UlidPkMixin, CreatedAtMixin, Base):
    """Tracked delivery attempt and exponential backoff retry state."""

    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        Index("ix_webhook_deliveries_retry", "status", "next_retry_at"),
        Index("ix_webhook_deliveries_endpoint", "endpoint_id"),
    )

    endpoint_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("webhook_endpoints.id", ondelete="CASCADE"),
        nullable=False,
    )
    event_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False)
    attempt: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=DeliveryStatus.pending.value,
        server_default=DeliveryStatus.pending.value,
    )
    response_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    next_retry_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


__all__ = ["WebhookDeliveryModel"]
