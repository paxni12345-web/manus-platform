"""Unit tests for `incident_drills` compliance evidence collector."""

from __future__ import annotations

from packages.enterprise.compliance.controls.incident_drills.collector import (
    IncidentDrillsCollector,
    collect,
)


def test_incident_drills_collector_pass_and_fail() -> None:
    collector = IncidentDrillsCollector()
    assert collector.control.id == "incident_drills"
    pass_rec = collector.collect(
        "org-1", {"compliant": True, "checked": True, "source": "ci"}
    )
    assert pass_rec.result == "pass"
    assert pass_rec.control_id == "incident_drills"
    assert len(pass_rec.sha256_hash) == 64

    fail_rec = collect("org-1", {"compliant": False, "checked": True})
    assert fail_rec.result == "fail"
