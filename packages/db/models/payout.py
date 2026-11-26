"""ORM models for creator balances and payout disbursement records.

Callers: MarketplaceRepository, creator/admin routers, marketplace_worker, Alembic 0026.
Constraints: Store provider_ref only; never store raw tax IDs or bank account numbers.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    MONEY_TYPE,
    Base,
    TimestampMixin,
    UlidPkMixin,
)


class CreatorBalanceModel(UlidPkMixin, TimestampMixin, Base):
    """Accrued available and pending creator earnings per currency."""

    __tablename__ = "creator_balances"
    __table_args__ = (
        UniqueConstraint(
            "owner", "currency", name="uq_creator_balances_owner_currency"
        ),
    )

    owner: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="usd")
    available: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00")
    )
    pending: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.00")
    )


class PayoutModel(UlidPkMixin, TimestampMixin, Base):
    """Creator payout disbursement request and state."""

    __tablename__ = "payouts"

    owner: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="usd")
    state: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )
    provider_ref: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    kyc_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approvers: Mapped[list[Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=list
    )


__all__ = ["CreatorBalanceModel", "PayoutModel"]
