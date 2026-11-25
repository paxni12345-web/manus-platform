"""Unit tests for `vuln_scans` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.vuln_scans.collector import (
    VulnScansCollector,
    collect,
)


def test_vuln_scans_collector_pass_and_fail() -> None:
    collector = VulnScansCollector()
    assert collector.control.id == "vuln_scans"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "vuln_scans"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
