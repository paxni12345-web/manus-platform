"""Unit tests for decay verifying deactivation on performance drop or staleness."""

from __future__ import annotations

from datetime import timedelta

from packages.agent_core.learning.ext2.decay import apply_decay, compute_decay_weight
from packages.contracts.common import utc_now
from packages.contracts.learning import (
    LearningProposal,
    LearningProposalKind,
    LearningProposalStatus,
)


def test_decay_disables_proposal_when_eval_drops_or_unused() -> None:
    prop = LearningProposal(
        owner_id="u1",
        kind=LearningProposalKind.playbook,
        title="Formatting rules",
        body_ref="playbooks/p1",
        status=LearningProposalStatus.active_user,
        eval_delta=0.1,
    )

    degraded = apply_decay(prop, recent_eval_delta=-0.12)
    assert degraded.status == LearningProposalStatus.decayed

    stale = apply_decay(
        prop,
        last_used_at=utc_now() - timedelta(days=90),
        max_idle_days=60,
    )
    assert stale.status == LearningProposalStatus.decayed

    healthy = apply_decay(
        prop,
        last_used_at=utc_now() - timedelta(days=5),
        recent_eval_delta=0.05,
    )
    assert healthy.status == LearningProposalStatus.active_user
    assert (
        compute_decay_weight(base_weight=1.0, days_unused=30, recent_eval_delta=0.0)
        == 0.5
    )
