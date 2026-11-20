"""ORM model for versioned agent execution checkpoints.

Callers: checkpoint_repo, agent_core checkpointer, and worker crash recovery.
Constraints: Composite PK (task_id, step_seq); portable JSON/JSONB state snapshot.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin


class CheckpointModel(CreatedAtMixin, Base):
    """Serialized AgentStateSnapshot persisted at step boundaries for crash recovery."""

    __tablename__ = "checkpoints"
    __table_args__ = (
        CheckConstraint("step_seq >= 0", name="ck_checkpoints_step_seq_non_negative"),
        CheckConstraint(
            "state_version >= 1", name="ck_checkpoints_state_version_positive"
        ),
    )

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        primary_key=True,
    )
    step_seq: Mapped[int] = mapped_column(Integer, primary_key=True)
    state_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    state: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=dict,
    )


__all__ = ["CheckpointModel"]
