"""Progressive rollout activation: user -> team -> global without skipping steps.

Callers: API learning router, learning_worker.
Constraints: Cannot skip steps or activate unapproved proposals; <= 300 LOC.
"""

from __future__ import annotations

from typing import Final

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.learning import LearningProposal, LearningProposalStatus

_ALLOWED_PROMOTIONS: Final[dict[LearningProposalStatus, LearningProposalStatus]] = {
    LearningProposalStatus.approved: LearningProposalStatus.active_user,
    LearningProposalStatus.active_user: LearningProposalStatus.active_team,
    LearningProposalStatus.active_team: LearningProposalStatus.active_global,
}

_REQUIRED_ROLES: Final[dict[LearningProposalStatus, set[str]]] = {
    LearningProposalStatus.active_user: {"user", "team_admin", "org_admin"},
    LearningProposalStatus.active_team: {"team_admin", "org_admin"},
    LearningProposalStatus.active_global: {"org_admin"},
}


def activate_proposal(
    proposal: LearningProposal,
    *,
    target_status: LearningProposalStatus,
    actor_role: str = "user",
) -> LearningProposal:
    """Promote `proposal` one step along user -> team -> global."""
    expected_next = _ALLOWED_PROMOTIONS.get(proposal.status)
    if expected_next is None or expected_next != target_status:
        raise AppError(
            ErrorCode.INVALID_TRANSITION,
            f"Cannot transition from {proposal.status.value} to {target_status.value}",
        )

    allowed_roles = _REQUIRED_ROLES.get(target_status, set())
    if actor_role not in allowed_roles:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            f"Role '{actor_role}' cannot activate to {target_status.value}",
        )

    return proposal.model_copy(update={"status": target_status})


__all__ = ["activate_proposal"]
