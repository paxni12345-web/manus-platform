"""Unit tests for Feedback and FeedbackRating contracts.

Target: packages/contracts/feedback.py.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_task_id
from packages.contracts.feedback import Feedback, FeedbackRating


def test_feedback_comment_length_and_step_seq_bounds() -> None:
    """Feedback enforces comment <= 2000 chars and step_seq >= 0."""
    tid = new_task_id()
    fb = Feedback(
        task_id=tid,
        step_seq=3,
        rating=FeedbackRating.up,
        tags=["accurate", "fast"],
        comment="Great summary!",
    )
    assert fb.rating == FeedbackRating.up

    with pytest.raises(ValidationError):
        Feedback(
            task_id=tid,
            rating=FeedbackRating.down,
            comment="x" * 2001,
        )

    with pytest.raises(ValidationError):
        Feedback(
            task_id=tid,
            step_seq=-1,
            rating=FeedbackRating.down,
        )
