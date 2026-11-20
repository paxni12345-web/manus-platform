"""ORM model for task execution steps, idempotency keys, and token/cost accounting.

Callers: step_repo, agent step_runner, and worker crash recovery idempotency checks.
Constraints: UniqueConstraint('task_id', 'seq'), seq >= 1, Numeric(12, 6) cost.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.step import StepStatus
from packages.db.base import (
    JSONB_VARIANT,
    MONEY_TYPE,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    UlidPkMixin,
)


class StepModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent execution step supporting nested subagent parent references."""

    __tablename__ = "steps"
    __table_args__ = (
        UniqueConstraint("task_id", "seq", name="uq_steps_task_id_seq"),
        UniqueConstraint(
            "task_id", "idempotency_key", name="uq_steps_task_id_idempotency_key"
        ),
        Index("ix_steps_task_id_seq", "task_id", "seq"),
        CheckConstraint("seq >= 1", name="ck_steps_seq_positive"),
        CheckConstraint("tokens_in >= 0", name="ck_steps_tokens_in_non_negative"),
        CheckConstraint("tokens_out >= 0", name="ck_steps_tokens_out_non_negative"),
        CheckConstraint("cost_usd >= 0", name="ck_steps_cost_usd_non_negative"),
    )

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    parent_step_id: Mapped[str | None] = mapped_column(
        ULID_TYPE,
        ForeignKey("steps.id", ondelete="SET NULL"),
        nullable=True,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tool: Mapped[str] = mapped_column(String(128), nullable=False)
    args: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    result_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=StepStatus.pending.value,
        server_default=StepStatus.pending.value,
    )
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[Decimal] = mapped_column(
        MONEY_TYPE,
        nullable=False,
        default=Decimal("0"),
    )


__all__ = ["StepModel"]
