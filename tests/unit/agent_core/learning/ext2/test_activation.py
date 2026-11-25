"""Unit tests for progressive activation verifying no step skipping."""

from __future__ import annotations

import pytest

from packages.agent_core.learning.ext2.activation import activate_proposal
from packages.contracts.errors import AppError
from packages.contracts.learning import (
    LearningProposal,
    LearningProposalKind,
    LearningProposalStatus,
)


def test_progressive_activation_cannot_skip_steps() -> None:
    prop = LearningProposal(
        owner_id="user_1",
        kind=LearningProposalKind.skill,
        title="Weekly report",
        body_ref="skills/weekly-report",
        status=LearningProposalStatus.approved,
    )

    # Cannot jump directly from approved -> active_team or active_global
    with pytest.raises(AppError):
        activate_proposal(
            prop,
            target_status=LearningProposalStatus.active_team,
            actor_role="org_admin",
        )
    with pytest.raises(AppError):
        activate_proposal(
            prop,
            target_status=LearningProposalStatus.active_global,
            actor_role="org_admin",
        )

    step1 = activate_proposal(
        prop, target_status=LearningProposalStatus.active_user, actor_role="user"
    )
    assert step1.status == LearningProposalStatus.active_user

    # Cannot jump from active_user -> active_global
    with pytest.raises(AppError):
        activate_proposal(
            step1,
            target_status=LearningProposalStatus.active_global,
            actor_role="org_admin",
        )

    # Role check for team
    with pytest.raises(AppError):
        activate_proposal(
            step1, target_status=LearningProposalStatus.active_team, actor_role="user"
        )

    step2 = activate_proposal(
        step1,
        target_status=LearningProposalStatus.active_team,
        actor_role="team_admin",
    )
    assert step2.status == LearningProposalStatus.active_team

    step3 = activate_proposal(
        step2,
        target_status=LearningProposalStatus.active_global,
        actor_role="org_admin",
    )
    assert step3.status == LearningProposalStatus.active_global
