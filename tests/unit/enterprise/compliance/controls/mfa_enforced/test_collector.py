"""Unit tests for `mfa_enforced` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.mfa_enforced.collector import (
    MfaEnforcedCollector,
    collect,
)


def test_mfa_enforced_collector_pass_and_fail() -> None:
    collector = MfaEnforcedCollector()
    assert collector.control.id == "mfa_enforced"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "mfa_enforced"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
