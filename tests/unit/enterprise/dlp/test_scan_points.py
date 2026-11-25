"""Unit tests ensuring all six DLP scan points invoke DlpEngine."""

from __future__ import annotations

from packages.contracts.enterprise import (
    DlpAction,
    DlpPolicy,
    DlpRule,
    DlpScanPoint,
)
from packages.enterprise.dlp.scan_points import DlpScanPointRouter


def test_all_six_scan_points_call_engine() -> None:
    rules = [
        DlpRule(
            rule_id=f"r_{sp.value}",
            category="pii_email",
            scan_point=sp,
            action=DlpAction.redact,
        )
        for sp in DlpScanPoint
    ]
    policy = DlpPolicy(org_id="org_1", rules=rules)
    router = DlpScanPointRouter()
    email = "leak@example.com"

    results = [
        router.scan_user_prompt(f"prompt {email}", policy),
        router.scan_tool_args({"to": email}, policy),
        router.scan_tool_result(f"result {email}", policy),
        router.scan_file_upload(f"file {email}", policy),
        router.scan_output_export(f"export {email}", policy),
        router.scan_memory_write(f"memory {email}", policy),
    ]

    assert [r.scan_point for r in results] == list(DlpScanPoint)
    for res in results:
        assert len(res.findings) == 1
        assert email not in res.outcome.sanitized_text
