"""Unit tests for `dependency_updates` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.dependency_updates.collector import (
    DependencyUpdatesCollector,
    collect,
)


def test_dependency_updates_collector_pass_and_fail() -> None:
    collector = DependencyUpdatesCollector()
    assert collector.control.id == "dependency_updates"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "dependency_updates"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
