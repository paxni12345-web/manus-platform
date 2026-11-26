"""Unit tests for marketplace human review queue."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.marketplace import Submission, SubmissionStatus
from packages.marketplace.review_queue import (
    ReviewQueue,
    ReviewQueueError,
    SelfReviewError,
)


def _scanned_submission(submitter_id: str = "creator-1") -> Submission:
    return Submission(
        listing_id="listing-1",
        submitter_id=submitter_id,
        version="1.0.0",
        artifact_hash="a" * 32,
        scan_passed=True,
        status=SubmissionStatus.pending_review,
    )


def test_submitter_cannot_review_own_submission() -> None:
    queue = ReviewQueue()
    sub = _scanned_submission(submitter_id="creator-1")
    queue.enqueue(sub)

    with pytest.raises(SelfReviewError):
        queue.assign(sub.id, reviewer_id="creator-1")

    with pytest.raises(SelfReviewError):
        queue.decide(sub.id, reviewer_id="creator-1", approve=True, reason="LGTM")


def test_mandatory_reason_and_sla_tracking() -> None:
    queue = ReviewQueue()
    sub = _scanned_submission(submitter_id="creator-1")
    ticket = queue.enqueue(sub, sla_hours=12)

    assert queue.overdue_tickets(now=ticket.enqueued_at + timedelta(hours=13)) == [
        ticket
    ]

    with pytest.raises(ReviewQueueError):
        queue.decide(sub.id, reviewer_id="reviewer-2", approve=False, reason="   ")

    decided = queue.decide(
        sub.id,
        reviewer_id="reviewer-2",
        approve=True,
        reason="Verified manifest and clean code.",
    )
    assert decided.status == SubmissionStatus.approved
    assert decided.reviewer_id == "reviewer-2"
    assert queue.pending_tickets() == []


def test_unscanned_submission_rejected_from_queue() -> None:
    queue = ReviewQueue()
    sub = Submission(
        listing_id="listing-1",
        submitter_id="creator-1",
        version="1.0.0",
        artifact_hash="b" * 32,
        scan_passed=False,
        status=SubmissionStatus.scan_failed,
    )
    with pytest.raises(ReviewQueueError):
        queue.enqueue(sub)
