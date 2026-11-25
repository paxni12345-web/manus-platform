"""Unit tests for `dr_test` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.dr_test.collector import (
    DrTestCollector,
    collect,
)


def test_dr_test_collector_pass_and_fail() -> None:
    collector = DrTestCollector()
    assert collector.control.id == "dr_test"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "dr_test"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
