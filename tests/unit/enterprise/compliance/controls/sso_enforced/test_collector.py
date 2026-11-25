"""Unit tests for `sso_enforced` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.sso_enforced.collector import (
    SsoEnforcedCollector,
    collect,
)


def test_sso_enforced_collector_pass_and_fail() -> None:
    collector = SsoEnforcedCollector()
    assert collector.control.id == "sso_enforced"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "sso_enforced"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
