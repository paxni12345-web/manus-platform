"""ORM model for blind verification runs, acceptance criteria, and repair rounds.

Callers: verification_repo, API verification router, and UnitOfWork.
Constraints: Uses JSONB_VARIANT for cross-dialect SQLite/PG support; <= 300 LOC.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import ForeignKey, Index, desc
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    MONEY_TYPE,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    UlidPkMixin,
)


class VerificationRunModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent verification run storing criteria, verdict, and repair rounds."""

    __tablename__ = "verification_runs"
    __table_args__ = (
        Index(
            "ix_verification_runs_task_id_created_at",
            "task_id",
            desc("created_at"),
        ),
    )

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    criteria: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
    )
    verdict: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
    )
    rounds: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=list,
    )
    total_cost_usd: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("0"),
    )


__all__ = ["VerificationRunModel"]
