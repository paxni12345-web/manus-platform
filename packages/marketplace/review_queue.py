"""Human review queue with SLA tracking, mandatory reasons, and self-review block."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from packages.contracts.common import utc_now
from packages.contracts.marketplace import Submission, SubmissionStatus


class SelfReviewError(PermissionError):
    """Raised when a submitter attempts to assign or review their own submission."""


class ReviewQueueError(ValueError):
    """Raised on invalid review queue state or missing mandatory reason."""


@dataclass(frozen=True)
class ReviewTicket:
    """Queued submission awaiting human review with SLA deadline."""

    submission: Submission
    assigned_reviewer_id: str | None
    enqueued_at: datetime
    sla_deadline: datetime


@dataclass
class ReviewQueue:
    """In-memory human review queue for scanned marketplace submissions."""

    _tickets: dict[str, ReviewTicket] = field(default_factory=dict)

    def enqueue(self, submission: Submission, *, sla_hours: int = 24) -> ReviewTicket:
        """Add a scan-passed submission to the human review queue."""
        if (
            not submission.scan_passed
            or submission.status != SubmissionStatus.pending_review
        ):
            raise ReviewQueueError(
                "Only scan-passed submissions in pending_review status can be queued."
            )
        if submission.id in self._tickets:
            raise ReviewQueueError(f"Submission already queued: {submission.id}")
        now = utc_now()
        ticket = ReviewTicket(
            submission=submission,
            assigned_reviewer_id=None,
            enqueued_at=now,
            sla_deadline=now + timedelta(hours=sla_hours),
        )
        self._tickets[submission.id] = ticket
        return ticket

    def assign(self, submission_id: str, reviewer_id: str) -> ReviewTicket:
        """Assign a reviewer, blocking self-assignment."""
        ticket = self._get_ticket(submission_id)
        if reviewer_id == ticket.submission.submitter_id:
            raise SelfReviewError("Submitter cannot review their own submission.")
        updated = ReviewTicket(
            submission=ticket.submission,
            assigned_reviewer_id=reviewer_id,
            enqueued_at=ticket.enqueued_at,
            sla_deadline=ticket.sla_deadline,
        )
        self._tickets[submission_id] = updated
        return updated

    def decide(
        self,
        submission_id: str,
        reviewer_id: str,
        *,
        approve: bool,
        reason: str,
    ) -> Submission:
        """Approve or reject a queued submission with a mandatory reason."""
        ticket = self._get_ticket(submission_id)
        if reviewer_id == ticket.submission.submitter_id:
            raise SelfReviewError("Submitter cannot review their own submission.")
        cleaned_reason = reason.strip()
        if not cleaned_reason:
            raise ReviewQueueError("A non-empty decision reason is mandatory.")

        new_status = SubmissionStatus.approved if approve else SubmissionStatus.rejected
        decided = ticket.submission.model_copy(
            update={
                "reviewer_id": reviewer_id,
                "decision_reason": cleaned_reason,
                "status": new_status,
            }
        )
        del self._tickets[submission_id]
        return decided

    def pending_tickets(self) -> list[ReviewTicket]:
        """Return all currently queued review tickets."""
        return list(self._tickets.values())

    def overdue_tickets(self, *, now: datetime | None = None) -> list[ReviewTicket]:
        """Return queued tickets whose SLA deadline has passed."""
        ref = now or utc_now()
        return [t for t in self._tickets.values() if ref > t.sla_deadline]

    def _get_ticket(self, submission_id: str) -> ReviewTicket:
        ticket = self._tickets.get(submission_id)
        if ticket is None:
            raise ReviewQueueError(f"Submission not in review queue: {submission_id}")
        return ticket
