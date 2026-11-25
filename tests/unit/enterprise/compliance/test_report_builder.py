"""Unit tests for ComplianceReport covering all enabled controls."""

from __future__ import annotations

from packages.enterprise.compliance.controls_registry import ControlsRegistry
from packages.enterprise.compliance.evidence_runner import EvidenceRunner
from packages.enterprise.compliance.gap_analysis import analyze_gaps
from packages.enterprise.compliance.report_builder import build_compliance_report


def test_report_covers_every_enabled_control() -> None:
    registry = ControlsRegistry.discover()
    runner = EvidenceRunner(registry)
    runner.run_all(
        "org_1",
        {"access_reviews": {"compliant": False}},
        framework="SOC2",
    )

    report = build_compliance_report("org_1", registry, runner.ledger, framework="SOC2")
    assert len(report.rows) == 25
    assert report.passed_count == 24
    assert report.failed_count == 1
    assert report.missing_count == 0

    gaps = analyze_gaps("org_1", registry, runner.ledger, framework="SOC2")
    assert len(gaps) == 1
    assert gaps[0].control_id == "access_reviews"
    assert gaps[0].reason == "failed_control"
