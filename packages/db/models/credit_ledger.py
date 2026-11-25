"""Append-only ORM model for owner credit ledger movements.

Callers: CreditRepository and Alembic migrations.
Constraints: Append-only; amount > 0; Decimal/NUMERIC(12, 6) only.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.billing import LedgerKind
from packages.db.base import MONEY_TYPE, Base, CreatedAtMixin, UlidPkMixin


class CreditLedgerModel(UlidPkMixin, CreatedAtMixin, Base):
    """Immutable append-only credit ledger entry for an owner."""

    __tablename__ = "credit_ledger"
    __table_args__ = (
        Index("ix_credit_ledger_owner_created", "owner", "created_at"),
        Index("ix_credit_ledger_owner_kind_ref", "owner", "kind", "ref"),
        CheckConstraint("amount > 0", name="ck_credit_ledger_amount_pos"),
    )

    owner: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=LedgerKind.grant.value,
    )
    amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    task_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    ref: Mapped[str] = mapped_column(String(256), nullable=False, default="")


__all__ = ["CreditLedgerModel"]
