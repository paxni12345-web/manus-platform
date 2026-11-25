"""Unit tests for ForgetService verifying lineage-based removal."""

from __future__ import annotations

from packages.agent_core.learning.ext2.forget import ForgetService
from packages.agent_core.learning.ext2.reflection_store import ReflectionStore
from packages.contracts.learning import (
    LearningProposal,
    LearningProposalKind,
    LearningProposalStatus,
)


def test_forget_task_removes_derived_proposals_and_lessons() -> None:
    reflections = ReflectionStore()
    reflections.add_lesson(
        owner_id="u1",
        task_type="billing",
        text="Verify VAT 7% before finalizing invoice",
        source_task_id="task_secret",
    )
    reflections.add_lesson(
        owner_id="u1",
        task_type="billing",
        text="Include invoice number in subject",
        source_task_id="task_keep",
    )

    p_derived = LearningProposal(
        proposal_id="prop_derived",
        owner_id="u1",
        kind=LearningProposalKind.skill,
        title="Invoice skill",
        body_ref="skills/invoice",
        source_runs=["task_secret", "task_other"],
        status=LearningProposalStatus.active_user,
    )
    p_clean = LearningProposal(
        proposal_id="prop_clean",
        owner_id="u1",
        kind=LearningProposalKind.playbook,
        title="Clean playbook",
        body_ref="playbooks/clean",
        source_runs=["task_keep"],
        status=LearningProposalStatus.active_user,
    )

    svc = ForgetService(
        proposals=[p_derived, p_clean],
        reflection_store=reflections,
    )
    forgotten = svc.forget_task("task_secret")
    assert forgotten == ["prop_derived"]

    active_ids = [p.proposal_id for p in svc.active_proposals("u1")]
    assert active_ids == ["prop_clean"]
    remaining_lessons = reflections.list_lessons(owner_id="u1")
    assert [lesson.source_task_id for lesson in remaining_lessons] == ["task_keep"]
