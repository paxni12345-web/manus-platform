"""Unit tests for `change_management` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.change_management.collector import (
    ChangeManagementCollector,
    collect,
)


def test_change_management_collector_pass_and_fail() -> None:
    collector = ChangeManagementCollector()
    assert collector.control.id == "change_management"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "change_management"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
