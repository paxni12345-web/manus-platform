"""Async repository for task and step user satisfaction feedback.

Callers: API feedback router, evals pipeline, and UnitOfWork.
Constraints: Upserts by UniqueConstraint(task_id, user_id).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.db.models.feedback import FeedbackModel
from packages.db.repositories.base import BaseRepo


class FeedbackRepository(BaseRepo[FeedbackModel]):
    """Repository managing task feedback ratings, tags, and tag aggregation."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, FeedbackModel)

    async def add_feedback(
        self,
        *,
        task_id: str,
        user_id: str,
        rating: str,
        tags: Sequence[str] = (),
        comment: str | None = None,
        step_seq: int | None = None,
        feedback_id: str | None = None,
    ) -> FeedbackModel:
        """Create or update feedback for (task_id, user_id)."""
        stmt = select(FeedbackModel).where(
            FeedbackModel.task_id == task_id,
            FeedbackModel.user_id == user_id,
        )
        existing = await self.session.scalar(stmt)
        if existing is not None:
            existing.rating = rating
            existing.tags = list(tags)
            existing.comment = comment
            existing.step_seq = step_seq
            await self.session.flush()
            return existing

        row = FeedbackModel(
            id=feedback_id or new_ulid(),
            task_id=task_id,
            user_id=user_id,
            step_seq=step_seq,
            rating=rating,
            tags=list(tags),
            comment=comment,
        )
        return await self.add(row)

    async def get_for_task(self, task_id: str) -> list[FeedbackModel]:
        """List all feedback rows for a task."""
        stmt = (
            select(FeedbackModel)
            .where(FeedbackModel.task_id == task_id)
            .order_by(FeedbackModel.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def aggregate_by_tag(self, *, rating: str | None = None) -> dict[str, int]:
        """Return frequency counts of feedback tags, optionally filtered by rating."""
        stmt = select(FeedbackModel.tags)
        if rating is not None:
            stmt = stmt.where(FeedbackModel.rating == rating)
        counts: Counter[str] = Counter()
        for tag_list in (await self.session.scalars(stmt)).all():
            counts.update(tag_list)
        return dict(counts)


__all__ = ["FeedbackRepository"]
