"""User review queue for approving, editing, or rejecting learning proposals.

Callers: learning_worker, activation, API learning router.
Constraints: Explicit user approval required before activation; <= 300 LOC.
"""

from __future__ import annotations

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.learning import LearningProposal, LearningProposalStatus


class UserReviewQueue:
    """In-memory review queue enforcing owner checks and explicit approval."""

    def __init__(self) -> None:
        self._items: dict[str, LearningProposal] = {}

    def enqueue(self, proposal: LearningProposal) -> LearningProposal:
        """Add a proposal in `pending` status."""
        pending = proposal.model_copy(
            update={"status": LearningProposalStatus.pending, "decided_at": None}
        )
        self._items[pending.proposal_id] = pending
        return pending

    def get(self, proposal_id: str) -> LearningProposal | None:
        return self._items.get(proposal_id)

    def list_for_owner(
        self, owner_id: str, *, status: LearningProposalStatus | None = None
    ) -> list[LearningProposal]:
        return [
            item
            for item in self._items.values()
            if item.owner_id == owner_id and (status is None or item.status == status)
        ]

    def _require_owned(self, proposal_id: str, owner_id: str) -> LearningProposal:
        item = self._items.get(proposal_id)
        if item is None or item.owner_id != owner_id:
            raise AppError(ErrorCode.NOT_FOUND_FILE, "Learning proposal not found")
        return item

    def approve(self, proposal_id: str, *, owner_id: str) -> LearningProposal:
        """Explicitly approve a pending or edited proposal."""
        item = self._require_owned(proposal_id, owner_id)
        if item.status not in {
            LearningProposalStatus.pending,
            LearningProposalStatus.edited,
        }:
            raise AppError(
                ErrorCode.INVALID_TRANSITION,
                f"Cannot approve proposal in status {item.status.value}",
            )
        updated = item.model_copy(
            update={
                "status": LearningProposalStatus.approved,
                "decided_at": utc_now(),
            }
        )
        self._items[proposal_id] = updated
        return updated

    def edit(
        self,
        proposal_id: str,
        *,
        owner_id: str,
        title: str | None = None,
        summary: str | None = None,
        approve: bool = False,
    ) -> LearningProposal:
        """Edit a proposal's title or summary; optionally approve in the same step."""
        item = self._require_owned(proposal_id, owner_id)
        next_status = (
            LearningProposalStatus.approved
            if approve
            else LearningProposalStatus.edited
        )
        updated = item.model_copy(
            update={
                "title": title if title is not None else item.title,
                "summary": summary if summary is not None else item.summary,
                "status": next_status,
                "decided_at": utc_now() if approve else item.decided_at,
            }
        )
        self._items[proposal_id] = updated
        return updated

    def reject(self, proposal_id: str, *, owner_id: str) -> LearningProposal:
        """Explicitly reject a proposal so it cannot be activated."""
        item = self._require_owned(proposal_id, owner_id)
        updated = item.model_copy(
            update={
                "status": LearningProposalStatus.rejected,
                "decided_at": utc_now(),
            }
        )
        self._items[proposal_id] = updated
        return updated

    def is_approved_for_activation(self, proposal_id: str) -> bool:
        item = self._items.get(proposal_id)
        if item is None:
            return False
        return item.status in {
            LearningProposalStatus.approved,
            LearningProposalStatus.active_user,
            LearningProposalStatus.active_team,
            LearningProposalStatus.active_global,
        }


__all__ = ["UserReviewQueue"]
