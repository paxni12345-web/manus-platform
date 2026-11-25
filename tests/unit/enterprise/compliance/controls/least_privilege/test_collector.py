"""Unit tests for `least_privilege` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.least_privilege.collector import (
    LeastPrivilegeCollector,
    collect,
)


def test_least_privilege_collector_pass_and_fail() -> None:
    collector = LeastPrivilegeCollector()
    assert collector.control.id == "least_privilege"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "least_privilege"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
