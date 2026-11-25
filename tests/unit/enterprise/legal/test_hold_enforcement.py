"""Unit tests for HoldEnforcementService and PDPA conflict precedence."""

from __future__ import annotations

from packages.enterprise.legal.hold_enforcement import (
    DeletionSource,
    HoldEnforcementService,
    PrecedenceMode,
)
from packages.enterprise.legal.legal_hold import LegalHoldRegistry


def test_held_data_blocks_retention_user_and_pdpa_under_legal_hold_first() -> None:
    registry = LegalHoldRegistry()
    registry.create_hold(
        hold_id="hold_1",
        org_id="org_1",
        reason="Active subpoena",
        created_by="legal_1",
        user_ids=["user_1"],
    )
    enforcer = HoldEnforcementService(
        registry, precedence_mode=PrecedenceMode.legal_hold_first
    )

    for src in (
        DeletionSource.retention,
        DeletionSource.user_delete,
        DeletionSource.pdpa_erasure,
    ):
        decision = enforcer.evaluate_deletion(
            org_id="org_1", source=src, user_id="user_1"
        )
        assert decision.allowed is False
        assert decision.blocking_hold_ids == ("hold_1",)
        assert "hold_1" in decision.reason


def test_pdpa_statutory_override_precedence_when_approved() -> None:
    registry = LegalHoldRegistry()
    registry.create_hold(
        hold_id="hold_1",
        org_id="org_1",
        reason="Internal audit",
        created_by="legal_1",
        user_ids=["user_1"],
    )
    enforcer = HoldEnforcementService(
        registry, precedence_mode=PrecedenceMode.pdpa_statutory_override
    )

    denied_without_approval = enforcer.evaluate_deletion(
        org_id="org_1",
        source=DeletionSource.pdpa_erasure,
        user_id="user_1",
        pdpa_statutory_override_approved=False,
    )
    assert denied_without_approval.allowed is False

    allowed_with_approval = enforcer.evaluate_deletion(
        org_id="org_1",
        source=DeletionSource.pdpa_erasure,
        user_id="user_1",
        pdpa_statutory_override_approved=True,
    )
    assert allowed_with_approval.allowed is True
    assert "PDPA statutory override" in allowed_with_approval.reason
