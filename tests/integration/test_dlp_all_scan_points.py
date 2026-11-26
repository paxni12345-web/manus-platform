"""Integration test: DLP scanning across all six pipeline scan points."""

from __future__ import annotations

import pytest

from packages.contracts.enterprise import (
    DlpAction,
    DlpPolicy,
    DlpRule,
    DlpScanPoint,
)
from packages.enterprise.dlp.scan_points import DlpScanPointRouter


@pytest.mark.integration
def test_dlp_all_six_scan_points_detect_and_act() -> None:
    policy = DlpPolicy(
        org_id="org-dlp-1",
        default_action=DlpAction.redact,
        rules=[
            DlpRule(
                rule_id="r-prompt",
                category="secret_api_key",
                scan_point=DlpScanPoint.user_prompt,
                action=DlpAction.block,
            ),
            DlpRule(
                rule_id="r-export",
                category="secret_api_key",
                scan_point=DlpScanPoint.output_export,
                action=DlpAction.block,
            ),
        ],
    )
    router = DlpScanPointRouter()
    secret = "sk-proj-1234567890abcdefghijklmnop"

    r_prompt = router.scan_user_prompt(f"Use key {secret}", policy)
    r_args = router.scan_tool_args({"token": secret}, policy)
    r_result = router.scan_tool_result(f"Result had {secret}", policy)
    r_upload = router.scan_file_upload(f"API_KEY={secret}", policy)
    r_export = router.scan_output_export(f"Exported: {secret}", policy)
    r_memory = router.scan_memory_write(f"Remember {secret}", policy)

    results = [
        (DlpScanPoint.user_prompt, r_prompt),
        (DlpScanPoint.tool_args, r_args),
        (DlpScanPoint.tool_result, r_result),
        (DlpScanPoint.file_upload, r_upload),
        (DlpScanPoint.output_export, r_export),
        (DlpScanPoint.memory_write, r_memory),
    ]
    for expected_point, res in results:
        assert res.scan_point == expected_point
        assert len(res.findings) >= 1
        assert all(secret not in f.redacted_preview for f in res.findings)

    assert r_prompt.outcome.blocked
    assert r_export.outcome.blocked
    assert secret not in r_args.outcome.sanitized_text
    assert secret not in r_memory.outcome.sanitized_text
