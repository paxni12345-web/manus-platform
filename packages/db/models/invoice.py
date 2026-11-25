"""ORM model for customer billing invoices synchronized from Stripe.

Callers: InvoiceRepository, billing invoice service, and Alembic migrations.
Constraints: Uses Decimal/NUMERIC(12, 6) for amount; unique stripe_id for upserts.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.billing import PaymentStatus
from packages.db.base import MONEY_TYPE, Base, TimestampMixin, UlidPkMixin


class InvoiceModel(UlidPkMixin, TimestampMixin, Base):
    """Persistent customer invoice synced from Stripe."""

    __tablename__ = "invoices"
    __table_args__ = (
        Index("ix_invoices_owner_period", "owner", "period"),
        CheckConstraint("amount >= 0", name="ck_invoices_amount_nonneg"),
    )

    owner: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    stripe_id: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        unique=True,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="usd")
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PaymentStatus.pending.value,
    )
    period: Mapped[str] = mapped_column(String(64), nullable=False)
    pdf_key: Mapped[str | None] = mapped_column(String(512), nullable=True)


__all__ = ["InvoiceModel"]
