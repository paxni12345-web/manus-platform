"""Unit tests for `vendor_reviews` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.vendor_reviews.collector import (
    VendorReviewsCollector,
    collect,
)


def test_vendor_reviews_collector_pass_and_fail() -> None:
    collector = VendorReviewsCollector()
    assert collector.control.id == "vendor_reviews"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "vendor_reviews"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
