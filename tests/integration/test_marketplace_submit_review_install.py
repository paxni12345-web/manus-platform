"""Integration test: marketplace submit -> scan -> review -> publish -> install."""

from __future__ import annotations

import pytest

from packages.contracts.marketplace import (
    Listing,
    ListingStatus,
    ListingType,
    SubmissionStatus,
)
from packages.marketplace.automated_scan import BundleInput
from packages.marketplace.install_service import (
    InstallService,
    InstallVerificationError,
    sign_artifact,
)
from packages.marketplace.listings import ListingStore
from packages.marketplace.review_queue import ReviewQueue, SelfReviewError
from packages.marketplace.submission import SubmissionPipeline
from packages.marketplace.versions import VersionRegistry


@pytest.mark.integration
def test_marketplace_submit_scan_review_publish_install_uninstall() -> None:
    listings = ListingStore()
    queue = ReviewQueue()
    versions = VersionRegistry()
    pipeline = SubmissionPipeline(listings=listings, review_queue=queue)
    installer = InstallService(versions=versions, signing_key="mkt-signing-secret")

    listing = listings.create(
        Listing(
            slug="csv-analyzer",
            title="CSV Analyzer",
            listing_type=ListingType.skill,
            owner_id="creator-1",
            version="1.0.0",
            permissions=("files:read",),
        )
    )

    artifact = b"skill-bundle-tar-gz-v1"
    digest, sig = sign_artifact(artifact, "mkt-signing-secret")

    # Malicious bundle fails automated scan and never enters review queue
    bad_sub = pipeline.submit(
        listing_id=listing.id,
        submitter_id="creator-1",
        version="1.0.0",
        artifact_hash=digest,
        bundle=BundleInput(
            listing_type=ListingType.skill,
            declared_permissions=("files:read",),
            requested_permissions=("files:read",),
            files={"run.py": "eval(user_input)"},
        ),
    )
    assert bad_sub.status == SubmissionStatus.scan_failed
    assert not bad_sub.scan_passed
    assert len(queue.pending_tickets()) == 0

    # Clean bundle passes scan and enters review queue
    good_sub = pipeline.submit(
        listing_id=listing.id,
        submitter_id="creator-1",
        version="1.0.0",
        artifact_hash=digest,
        bundle=BundleInput(
            listing_type=ListingType.skill,
            declared_permissions=("files:read",),
            requested_permissions=("files:read",),
            skill_md="# CSV Analyzer\nReads CSV files.",
            files={"run.py": "def main():\n    return 'ok'\n"},
        ),
    )
    assert good_sub.status == SubmissionStatus.pending_review
    assert good_sub.scan_passed

    # Self-review is blocked
    with pytest.raises(SelfReviewError):
        pipeline.finalize_review(
            submission_id=good_sub.id,
            reviewer_id="creator-1",
            approve=True,
            reason="Self approve",
        )

    # Independent reviewer approves -> listing published
    decided, published = pipeline.finalize_review(
        submission_id=good_sub.id,
        reviewer_id="reviewer-9",
        approve=True,
        reason="Clean scan and verified permissions",
    )
    assert decided.status == SubmissionStatus.approved
    assert published.status == ListingStatus.published

    versions.publish_version(
        listing_id=listing.id,
        version="1.0.0",
        artifact_hash=digest,
        signature=sig,
    )

    # Missing permission approval is rejected
    with pytest.raises(InstallVerificationError, match="permissions"):
        installer.install(
            workspace_id="ws-1",
            listing=published,
            version="1.0.0",
            artifact_bytes=artifact,
            signature=sig,
            approved_permissions=(),
        )

    # Valid install + uninstall
    pkg = installer.install(
        workspace_id="ws-1",
        listing=published,
        version="1.0.0",
        artifact_bytes=artifact,
        signature=sig,
        approved_permissions=("files:read",),
    )
    assert pkg.artifact_hash == digest
    assert len(installer.list_installed("ws-1")) == 1
    assert installer.uninstall("ws-1", listing.id)
    assert installer.list_installed("ws-1") == []
