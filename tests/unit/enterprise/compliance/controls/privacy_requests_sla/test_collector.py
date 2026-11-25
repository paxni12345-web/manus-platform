"""Unit tests for `privacy_requests_sla` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.privacy_requests_sla.collector import (
    PrivacyRequestsSlaCollector,
    collect,
)


def test_privacy_requests_sla_collector_pass_and_fail() -> None:
    collector = PrivacyRequestsSlaCollector()
    assert collector.control.id == "privacy_requests_sla"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "privacy_requests_sla"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
