"""Unit tests for DLP incident reports ensuring no raw values are stored."""

from __future__ import annotations

from packages.contracts.enterprise import (
    DlpAction,
    DlpPolicy,
    DlpRule,
    DlpScanPoint,
)
from packages.enterprise.dlp.engine import DlpEngine
from packages.enterprise.dlp.reports import build_dlp_report


def test_report_contains_no_raw_sensitive_values() -> None:
    raw_secret = "AKIAIOSFODNN7EXAMPLE"
    engine = DlpEngine()
    policy = DlpPolicy(
        org_id="org_1",
        rules=[
            DlpRule(
                rule_id="r_aws",
                category="secret_aws_key",
                scan_point=DlpScanPoint.tool_result,
                action=DlpAction.redact,
            )
        ],
    )
    scan_res = engine.scan(f"leaked key {raw_secret}", policy, DlpScanPoint.tool_result)
    report = build_dlp_report("org_1", list(scan_res.findings))

    assert report.total_findings == 1
    assert report.by_category["secret_aws_key"] == 1
    assert report.by_action["redact"] == 1
    serialized = repr(report)
    assert raw_secret not in serialized
