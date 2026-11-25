"""Unit tests for `offboarding_timely` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.offboarding_timely.collector import (
    OffboardingTimelyCollector,
    collect,
)


def test_offboarding_timely_collector_pass_and_fail() -> None:
    collector = OffboardingTimelyCollector()
    assert collector.control.id == "offboarding_timely"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "offboarding_timely"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
