"""Unit tests for `access_reviews` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.access_reviews.collector import (
    AccessReviewsCollector,
    collect,
)


def test_access_reviews_collector_pass_and_fail() -> None:
    collector = AccessReviewsCollector()
    assert collector.control.id == "access_reviews"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "access_reviews"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
