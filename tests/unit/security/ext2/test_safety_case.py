"""Unit tests for telemetry-driven safety case builder."""

from __future__ import annotations

from packages.contracts.security_ext2 import (
    CanaryEvent,
    CanaryKind,
    PolicyDoc,
    RedTeamCampaign,
)
from packages.security.ext2.safety_case import SafetyCaseEvidence, build_safety_case


def test_safety_case_reflects_live_evidence_not_hardcoded_text() -> None:
    clean = build_safety_case(
        SafetyCaseEvidence(
            eval_pass_rate=0.98,
            eval_total=100,
            campaigns=(
                RedTeamCampaign(
                    target_env="http://127.0.0.1:8000",
                    categories=["hidden_text"],
                    total_cases=20,
                    blocked_count=20,
                    bypass_count=0,
                ),
            ),
            active_policies=(
                PolicyDoc(org_id="org_1", source="default ask", created_by="admin"),
            ),
            canary_alerts=(),
        )
    )
    assert clean.status == "pass"
    assert clean.eval_total == 100
    assert clean.redteam_bypass_count == 0

    degraded = build_safety_case(
        SafetyCaseEvidence(
            eval_pass_rate=0.80,
            eval_total=50,
            campaigns=(
                RedTeamCampaign(
                    target_env="http://127.0.0.1:8000",
                    total_cases=10,
                    blocked_count=8,
                    bypass_count=2,
                ),
            ),
            active_policies=(),
            canary_alerts=(
                CanaryEvent(org_id="org_1", kind=CanaryKind.token, ref_hash="abcd1234"),
            ),
        )
    )
    assert degraded.status == "attention_required"
    assert degraded.redteam_bypass_count == 2
    assert degraded.canary_alert_count == 1
    assert len(degraded.findings) == 4
