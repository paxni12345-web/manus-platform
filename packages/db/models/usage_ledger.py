"""Append-only ORM model for metered cost and token usage ledger entries.

Records exact USD spend using Decimal/NUMERIC(12, 6) for billing and Cost Guard.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.usage import UsageKind
from packages.db.base import MONEY_TYPE, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class UsageLedgerModel(UlidPkMixin, CreatedAtMixin, Base):
    """Append-only financial and token accounting entry."""

    __tablename__ = "usage_ledger"
    __table_args__ = (
        Index("ix_usage_ledger_user_created", "user_id", "created_at"),
        CheckConstraint("amount_usd >= 0", name="ck_usage_ledger_amount_usd_nonneg"),
        CheckConstraint(
            "tokens_in >= 0 AND tokens_out >= 0 "
            "AND cache_read_tokens >= 0 AND cache_write_tokens >= 0",
            name="ck_usage_ledger_tokens_nonneg",
        ),
    )

    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    kind: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=UsageKind.llm.value,
    )
    model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tool: Mapped[str | None] = mapped_column(String(128), nullable=True)
    amount_usd: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("0"),
    )
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cache_read_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cache_write_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


__all__ = ["UsageLedgerModel"]
