"""Unit tests for `availability_slo` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.availability_slo.collector import (
    AvailabilitySloCollector,
    collect,
)


def test_availability_slo_collector_pass_and_fail() -> None:
    collector = AvailabilitySloCollector()
    assert collector.control.id == "availability_slo"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "availability_slo"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
