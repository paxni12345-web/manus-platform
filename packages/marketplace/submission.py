"""End-to-end marketplace submission pipeline: validate -> scan -> queue -> publish."""

from __future__ import annotations

from dataclasses import dataclass, field

from packages.contracts.marketplace import (
    Listing,
    ListingStatus,
    Submission,
    SubmissionStatus,
)
from packages.marketplace.automated_scan import BundleInput, scan_bundle
from packages.marketplace.listings import ListingPermissionError, ListingStore
from packages.marketplace.review_queue import ReviewQueue


class SubmissionValidationError(ValueError):
    """Raised when submission metadata or structure is invalid."""


@dataclass
class SubmissionPipeline:
    """Coordinates bundle validation, automated scan, review queue, and publishing."""

    listings: ListingStore
    review_queue: ReviewQueue
    _submissions: dict[str, Submission] = field(default_factory=dict)

    def submit(
        self,
        *,
        listing_id: str,
        submitter_id: str,
        version: str,
        artifact_hash: str,
        bundle: BundleInput,
    ) -> Submission:
        """Validate structure, run automated scan, and enqueue only if scan passes."""
        listing = self.listings.get(listing_id)
        if listing.owner_id != submitter_id:
            raise ListingPermissionError(
                f"Submitter {submitter_id} does not own listing {listing_id}"
            )
        if len(artifact_hash.strip()) < 16:
            raise SubmissionValidationError("artifact_hash must be at least 16 chars")
        if not version.strip():
            raise SubmissionValidationError("version must not be empty")

        report = scan_bundle(bundle)
        if not report.passed:
            failed = Submission(
                listing_id=listing_id,
                submitter_id=submitter_id,
                version=version,
                artifact_hash=artifact_hash,
                scan_passed=False,
                scan_findings=report.finding_messages,
                status=SubmissionStatus.scan_failed,
            )
            self._submissions[failed.id] = failed
            return failed

        passed = Submission(
            listing_id=listing_id,
            submitter_id=submitter_id,
            version=version,
            artifact_hash=artifact_hash,
            scan_passed=True,
            scan_findings=(),
            status=SubmissionStatus.pending_review,
        )
        self._submissions[passed.id] = passed
        self.listings.set_status(listing_id, ListingStatus.in_review)
        self.review_queue.enqueue(passed)
        return passed

    def finalize_review(
        self,
        *,
        submission_id: str,
        reviewer_id: str,
        approve: bool,
        reason: str,
    ) -> tuple[Submission, Listing]:
        """Record human review decision and publish or return listing to draft."""
        decided = self.review_queue.decide(
            submission_id, reviewer_id=reviewer_id, approve=approve, reason=reason
        )
        self._submissions[submission_id] = decided
        target_status = ListingStatus.published if approve else ListingStatus.draft
        updated_listing = self.listings.set_status(decided.listing_id, target_status)
        return decided, updated_listing

    def get_submission(self, submission_id: str) -> Submission:
        """Retrieve a recorded submission by ID."""
        return self._submissions[submission_id]
