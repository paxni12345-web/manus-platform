"""ORM model for user task and step satisfaction feedback.

Callers: feedback_repo, API feedback router, and evals/learning pipeline.
Constraints: UniqueConstraint(task_id, user_id) supports idempotent upsert.
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class FeedbackModel(UlidPkMixin, CreatedAtMixin, Base):
    """User rating, tags, and optional comment attached to a task."""

    __tablename__ = "feedback"
    __table_args__ = (
        UniqueConstraint("task_id", "user_id", name="uq_feedback_task_user"),
    )

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    step_seq: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rating: Mapped[str] = mapped_column(String(8), nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSONB_VARIANT, nullable=False, default=list)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)


__all__ = ["FeedbackModel"]
