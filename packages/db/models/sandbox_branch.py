"""ORM models for forked sandbox branches and time-travel snapshots.

Callers: BranchRepository, Alembic migrations, and worker/API persistence.
Constraints: Uses shared ULID_TYPE, MONEY_TYPE, and Base mixins from packages.db.base.
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.sandbox_ext2 import BranchState
from packages.db.base import MONEY_TYPE, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class SandboxBranchModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent state record for a forked sandbox execution branch."""

    __tablename__ = "sandbox_branches"
    __table_args__ = (Index("ix_sandbox_branches_task_state", "task_id", "state"),)

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        nullable=True,
        index=True,
    )
    snapshot_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        nullable=False,
        index=True,
    )
    state: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=BranchState.pending.value,
        index=True,
    )
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("0.000000"),
    )
    budget_usd: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("0.500000"),
    )
    max_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    label: Mapped[str] = mapped_column(String(128), nullable=False, default="")


class SandboxSnapshotModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent metadata record for a copy-on-write sandbox snapshot."""

    __tablename__ = "sandbox_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "task_id",
            "step_seq",
            "storage_key",
            name="uq_sandbox_snapshots_task_step_key",
        ),
        Index("ix_sandbox_snapshots_task_step", "task_id", "step_seq"),
    )

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    step_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    storage_key: Mapped[str] = mapped_column(String(256), nullable=False)
    parent_snapshot_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        nullable=True,
    )
    size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


__all__ = ["SandboxBranchModel", "SandboxSnapshotModel"]
