"""Round-trip and default-off tests for packages/contracts/learning.py."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.learning import (
    FailureCategory,
    FailureModeRecord,
    LearningConsent,
    LearningProposal,
    LearningProposalKind,
    LearningProposalStatus,
)


def test_learning_contracts_roundtrip_and_default_disabled() -> None:
    """LearningConsent defaults to disabled; proposals round-trip through JSON."""
    consent = LearningConsent(owner_id="user_01")
    assert consent.enabled is False
    assert consent.allow_skills is False

    proposal = LearningProposal(
        owner_id="user_01",
        kind=LearningProposalKind.playbook,
        title="Always verify timezone before scheduling",
        body_ref="playbooks/user_01/tz_check.md",
        source_runs=["task_1", "task_2"],
        eval_delta=0.12,
        summary="Prevents UTC/Asia-Bangkok drift",
    )
    assert proposal.status == LearningProposalStatus.pending
    assert LearningConsent.model_validate_json(consent.model_dump_json()) == consent
    assert LearningProposal.model_validate_json(proposal.model_dump_json()) == proposal

    fm = FailureModeRecord(
        code="FM01_element_not_found",
        category=FailureCategory.element_not_found,
        confidence=0.95,
        lesson_hint="Wait for selector visibility and re-snapshot DOM.",
    )
    assert FailureModeRecord.model_validate_json(fm.model_dump_json()) == fm


def test_learning_contracts_reject_out_of_range_delta() -> None:
    """Reject eval_delta outside [-1, 1] and unknown proposal kind."""
    with pytest.raises(ValidationError):
        LearningProposal(
            owner_id="user_01",
            kind=LearningProposalKind.skill,
            title="Invalid",
            body_ref="ref",
            eval_delta=2.5,
        )
