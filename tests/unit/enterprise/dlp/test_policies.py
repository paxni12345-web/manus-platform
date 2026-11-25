"""Unit tests for DLP policy conflict detection and resolution."""

from __future__ import annotations

from packages.contracts.enterprise import (
    DlpAction,
    DlpPolicy,
    DlpRule,
    DlpScanPoint,
)
from packages.enterprise.dlp.policies import (
    detect_policy_conflicts,
    resolve_rule_for_category,
)


def test_detects_conflicting_rules_for_same_category_and_scan_point() -> None:
    policy = DlpPolicy(
        org_id="org_1",
        rules=[
            DlpRule(
                rule_id="r1",
                category="pii_email",
                scan_point=DlpScanPoint.output_export,
                action=DlpAction.allow,
            ),
            DlpRule(
                rule_id="r2",
                category="pii_email",
                scan_point=DlpScanPoint.output_export,
                action=DlpAction.block,
            ),
            DlpRule(
                rule_id="r3",
                category="pii_email",
                scan_point=DlpScanPoint.user_prompt,
                action=DlpAction.warn,
            ),
        ],
    )
    conflicts = detect_policy_conflicts(policy)
    assert len(conflicts) == 1
    assert conflicts[0].category == "pii_email"
    assert conflicts[0].scan_point == DlpScanPoint.output_export
    assert set(conflicts[0].rule_ids) == {"r1", "r2"}

    resolved = resolve_rule_for_category(
        policy, "pii_email", DlpScanPoint.output_export
    )
    assert resolved is not None
    assert resolved.action == DlpAction.block
