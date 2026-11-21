"""Task and step user feedback contracts.

Callers: db feedback_repo, API feedback router, and evals/learning.
Constraints: comment is bounded to <= 2000 chars; step_seq >= 0 when set.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from packages.contracts.common import TaskId


class FeedbackRating(StrEnum):
    """Binary user satisfaction rating for a task or step."""

    up = "up"
    down = "down"


class Feedback(BaseModel):
    """User feedback submission attached to a task and optional step sequence."""

    task_id: TaskId
    step_seq: int | None = Field(default=None, ge=0)
    rating: FeedbackRating
    tags: list[str] = Field(default_factory=list, max_length=10)
    comment: str | None = Field(default=None, max_length=2000)


__all__ = ["Feedback", "FeedbackRating"]
