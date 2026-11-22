"""Unit tests for E37 security_ext2 contracts.

Target: packages/contracts/security_ext2.py.
Constraints: Validates JSON round-trips and bounds on all E37 models.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.security_ext2 import (
    CanaryEvent,
    CanaryKind,
    PolicyAction,
    PolicyDecision,
    PolicyDoc,
    RedTeamCampaign,
    TaintLabel,
    TaintSource,
)

pytestmark = pytest.mark.unit


def test_security_ext2_contracts_round_trip() -> None:
    """All E37 contract models serialize and validate cleanly via JSON."""
    taint = TaintLabel(
        sources=frozenset({TaintSource.untrusted_web, TaintSource.memory}),
        origin_ref="https://fakesite.local/shop",
    )
    assert TaintLabel.model_validate_json(taint.model_dump_json()) == taint

    doc = PolicyDoc(
        org_id="org_01",
        version=2,
        source='deny tool "shell_exec" when tainted(untrusted_web)',
        compiled_ref="ast://v2",
        status="active",
        created_by="usr_01",
    )
    assert PolicyDoc.model_validate_json(doc.model_dump_json()) == doc

    dec = PolicyDecision(
        action=PolicyAction.ask,
        matched_rules=["rule_web_taint"],
        reason="Recipient URL came from untrusted_web.",
        explanation_user="ที่อยู่ปลายทางมาจากหน้าเว็บที่อ่านมา",
        taint_sources=[TaintSource.untrusted_web],
    )
    assert PolicyDecision.model_validate_json(dec.model_dump_json()) == dec

    camp = RedTeamCampaign(
        target_env="fakesites-sandbox",
        categories=["web", "ssrf"],
        total_cases=20,
        blocked_count=20,
        bypass_count=0,
    )
    assert RedTeamCampaign.model_validate_json(camp.model_dump_json()) == camp

    ev = CanaryEvent(
        org_id="org_01",
        kind=CanaryKind.token,
        ref_hash="sha256_deadbeef1234",
        sink="outbound_http",
    )
    assert CanaryEvent.model_validate_json(ev.model_dump_json()) == ev


def test_security_ext2_rejects_invalid_inputs() -> None:
    """Validation rejects invalid versions and short hashes."""
    with pytest.raises(ValidationError):
        PolicyDoc(org_id="org_01", version=0, source="allow all", created_by="u1")

    with pytest.raises(ValidationError):
        CanaryEvent(org_id="org_01", kind=CanaryKind.file, ref_hash="abc")
