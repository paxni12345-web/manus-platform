"""Integration test: legal hold precedence vs retention, PDPA, and user deletion."""

from __future__ import annotations

import pytest

from packages.enterprise.legal.hold_enforcement import (
    DeletionSource,
    HoldEnforcementService,
    PrecedenceMode,
)
from packages.enterprise.legal.legal_hold import LegalHoldRegistry


@pytest.mark.integration
def test_legal_hold_blocks_retention_pdpa_and_user_delete_until_released() -> None:
    registry = LegalHoldRegistry()
    registry.create_hold(
        hold_id="hold-1",
        org_id="org-legal",
        reason="Litigation preservation",
        created_by="counsel-1",
        user_ids=["user-target"],
        keywords=["invoice-99"],
    )

    strict_enforcer = HoldEnforcementService(
        registry, precedence_mode=PrecedenceMode.legal_hold_first
    )
    for src in (
        DeletionSource.retention,
        DeletionSource.pdpa_erasure,
        DeletionSource.user_delete,
    ):
        decision = strict_enforcer.evaluate_deletion(
            org_id="org-legal",
            source=src,
            user_id="user-target",
            content="record for invoice-99",
        )
        assert not decision.allowed
        assert decision.blocking_hold_ids == ("hold-1",)

    # PDPA statutory override mode allows PDPA erasure only when explicitly approved
    override_enforcer = HoldEnforcementService(
        registry, precedence_mode=PrecedenceMode.pdpa_statutory_override
    )
    denied_pdpa = override_enforcer.evaluate_deletion(
        org_id="org-legal",
        source=DeletionSource.pdpa_erasure,
        user_id="user-target",
        pdpa_statutory_override_approved=False,
    )
    assert not denied_pdpa.allowed

    approved_pdpa = override_enforcer.evaluate_deletion(
        org_id="org-legal",
        source=DeletionSource.pdpa_erasure,
        user_id="user-target",
        pdpa_statutory_override_approved=True,
    )
    assert approved_pdpa.allowed

    # Releasing the hold unblocks retention and user deletion
    registry.release_hold("hold-1")
    after_release = strict_enforcer.evaluate_deletion(
        org_id="org-legal",
        source=DeletionSource.retention,
        user_id="user-target",
    )
    assert after_release.allowed
    assert after_release.blocking_hold_ids == ()
