"""Unit tests for `code_review_enforced` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.code_review_enforced.collector import (
    CodeReviewEnforcedCollector,
    collect,
)


def test_code_review_enforced_collector_pass_and_fail() -> None:
    collector = CodeReviewEnforcedCollector()
    assert collector.control.id == "code_review_enforced"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "code_review_enforced"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
