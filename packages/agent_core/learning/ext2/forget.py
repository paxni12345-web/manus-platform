"""Lineage-based forgetting for deleting learned artifacts derived from a task.

Callers: retention_worker, learning_worker, API learning router.
Constraints: Revokes proposals and purges derived prompts/skills by task_id; <= 300 LOC.
"""

from __future__ import annotations

from packages.agent_core.learning.ext2.reflection_store import ReflectionStore
from packages.contracts.common import utc_now
from packages.contracts.learning import LearningProposal, LearningProposalStatus


class ForgetService:
    """Propagates deletion of a source `task_id` across proposals and stores."""

    def __init__(
        self,
        *,
        proposals: list[LearningProposal] | None = None,
        reflection_store: ReflectionStore | None = None,
    ) -> None:
        self._proposals: dict[str, LearningProposal] = {
            p.proposal_id: p for p in (proposals or [])
        }
        self._reflection_store = reflection_store
        self._prompt_skills: dict[str, set[str]] = {}

    def register_proposal(self, proposal: LearningProposal) -> None:
        """Register a proposal and index its source_runs lineage."""
        self._proposals[proposal.proposal_id] = proposal
        self._prompt_skills[proposal.proposal_id] = set(proposal.source_runs)

    def forget_task(self, task_id: str) -> list[str]:
        """Mark all proposals derived from `task_id` as forgotten and purge lessons."""
        forgotten_ids: list[str] = []
        for pid, prop in list(self._proposals.items()):
            lineage = self._prompt_skills.get(pid, set(prop.source_runs))
            if task_id in prop.source_runs or task_id in lineage:
                self._proposals[pid] = prop.model_copy(
                    update={
                        "status": LearningProposalStatus.forgotten,
                        "decided_at": utc_now(),
                    }
                )
                forgotten_ids.append(pid)

        if self._reflection_store is not None:
            self._reflection_store.delete_by_source_task(task_id)

        return forgotten_ids

    def active_proposals(self, owner_id: str) -> list[LearningProposal]:
        """Return non-forgotten, active proposals for prompt/skill injection."""
        active_statuses = {
            LearningProposalStatus.active_user,
            LearningProposalStatus.active_team,
            LearningProposalStatus.active_global,
        }
        return [
            p
            for p in self._proposals.values()
            if p.owner_id == owner_id and p.status in active_statuses
        ]


__all__ = ["ForgetService"]
