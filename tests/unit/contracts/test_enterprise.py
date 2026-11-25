"""Unit tests for enterprise governance and DLP contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256

import pytest
from pydantic import ValidationError

from packages.contracts.enterprise import (
    ComplianceControl,
    DlpAction,
    DlpFinding,
    DlpPolicy,
    DlpRule,
    DlpScanPoint,
    EvidenceRecord,
    IpAllowlist,
    KeyConfig,
    LegalHold,
    SessionPolicy,
    SiemConfig,
)


def test_enterprise_contracts_roundtrip() -> None:
    now = datetime(2026, 11, 26, 0, 0, tzinfo=UTC)
    digest = sha256(b"evidence").hexdigest()

    pol = DlpPolicy(
        org_id="org_01",
        rules=[
            DlpRule(rule_id="r1", category="th_id", scan_point=DlpScanPoint.user_prompt)
        ],
    )
    assert DlpPolicy.model_validate_json(pol.model_dump_json()) == pol

    ctrl = ComplianceControl(
        id="mfa_enforced",
        framework="SOC2",
        title="Mfa Enforced",
        collector_ref="packages.enterprise.compliance.controls.mfa_enforced.collector.MfaEnforcedCollector",
    )
    ev = EvidenceRecord(
        org_id="org_01",
        control_id=ctrl.id,
        result="pass",
        evidence_key="evidence/org_01/mfa_enforced.json",
        signed_at=now,
        sha256_hash=digest,
        summary="pass for mfa_enforced",
    )
    assert EvidenceRecord.model_validate_json(ev.model_dump_json()) == ev

    hold = LegalHold(
        hold_id="hold_1", org_id="org_01", reason="litigation", created_by="legal_1"
    )
    key = KeyConfig(
        org_id="org_01",
        provider="aws_kms",
        key_ref="arn:aws:kms:ap-southeast-1:0:key/1",
    )
    siem = SiemConfig(
        id="s1",
        org_id="org_01",
        siem_type="splunk_hec",
        endpoint="https://siem.example.com",
        secret_ref="sec_1",
    )
    sess = SessionPolicy(org_id="org_01")
    ips = IpAllowlist(org_id="org_01", cidrs=["10.0.0.0/8"])
    assert (
        hold.active
        and key.state == "active"
        and siem.enabled
        and sess.require_step_up_for_risky
        and ips.cidrs
    )


def test_dlp_finding_never_accepts_or_exposes_raw_value() -> None:
    assert not (
        set(DlpFinding.model_fields)
        & {"raw_value", "matched_text", "value", "secret", "plaintext"}
    )
    finding = DlpFinding(
        rule_id="r_secret",
        category="api_key",
        scan_point=DlpScanPoint.tool_result,
        action=DlpAction.redact,
        value_hash=sha256(b"sk-secret-value").hexdigest(),
        start_offset=10,
        end_offset=25,
    )
    assert finding.redacted_preview == "[REDACTED]"

    with pytest.raises(ValidationError):
        DlpFinding.model_validate(
            {
                "rule_id": "r_secret",
                "category": "api_key",
                "scan_point": "tool_result",
                "action": "redact",
                "value_hash": sha256(b"x").hexdigest(),
                "raw_value": "should_fail",
            }
        )
