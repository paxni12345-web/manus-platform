"""ORM models for enterprise sales quotes and signed contracts.

Callers: PartnerRepository / quotes router, Alembic 0026.
Constraints: Store terms_ref only; items stored as structured JSONB array.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    MONEY_TYPE,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    TimestampMixin,
    UlidPkMixin,
)


class QuoteModel(UlidPkMixin, TimestampMixin, Base):
    """Multi-item enterprise quote convertible to an invoice or signed contract."""

    __tablename__ = "quotes"

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="usd")
    items: Mapped[list[Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=list
    )
    total: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00")
    )
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="draft", index=True
    )
    valid_until: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class ContractModel(UlidPkMixin, CreatedAtMixin, Base):
    """Executed enterprise contract linked to an accepted quote."""

    __tablename__ = "contracts"

    quote_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("quotes.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    terms_ref: Mapped[str] = mapped_column(String(255), nullable=False)


__all__ = ["ContractModel", "QuoteModel"]
