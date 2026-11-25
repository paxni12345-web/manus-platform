"""Unit tests for UserReviewQueue verifying unapproved items cannot activate."""

from __future__ import annotations

import pytest

from packages.agent_core.learning.ext2.activation import activate_proposal
from packages.agent_core.learning.ext2.user_review_queue import UserReviewQueue
from packages.contracts.errors import AppError
from packages.contracts.learning import (
    LearningProposal,
    LearningProposalKind,
    LearningProposalStatus,
)


def test_unapproved_or_rejected_proposal_cannot_be_activated() -> None:
    queue = UserReviewQueue()
    prop = queue.enqueue(
        LearningProposal(
            owner_id="user_1",
            kind=LearningProposalKind.lesson,
            title="Check timezone",
            body_ref="lessons/l1.md",
        )
    )
    assert prop.status == LearningProposalStatus.pending
    assert queue.is_approved_for_activation(prop.proposal_id) is False

    with pytest.raises(AppError):
        activate_proposal(prop, target_status=LearningProposalStatus.active_user)

    rejected = queue.reject(prop.proposal_id, owner_id="user_1")
    assert rejected.status == LearningProposalStatus.rejected
    with pytest.raises(AppError):
        activate_proposal(rejected, target_status=LearningProposalStatus.active_user)

    prop2 = queue.enqueue(
        LearningProposal(
            owner_id="user_1",
            kind=LearningProposalKind.lesson,
            title="Check currency",
            body_ref="lessons/l2.md",
        )
    )
    approved = queue.approve(prop2.proposal_id, owner_id="user_1")
    activated = activate_proposal(
        approved, target_status=LearningProposalStatus.active_user
    )
    assert activated.status == LearningProposalStatus.active_user
