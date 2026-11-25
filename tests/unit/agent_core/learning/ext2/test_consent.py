"""Unit tests for ConsentManager verifying disabled-by-default gating."""

from __future__ import annotations

from packages.agent_core.learning.ext2.consent import ConsentManager
from packages.contracts.learning import LearningProposalKind


def test_consent_disabled_by_default_blocks_all_traces() -> None:
    mgr = ConsentManager()
    policy = mgr.get_policy("user_1")
    assert policy.enabled is False
    assert policy.allow_skills is False
    assert mgr.is_trace_allowed("user_1") is False
    assert mgr.is_kind_allowed("user_1", LearningProposalKind.skill) is False
    assert mgr.gate_traces("user_1", [{"task_id": "t1"}]) == []


def test_consent_enable_and_disable_revokes_trace_entry() -> None:
    mgr = ConsentManager()
    enabled = mgr.set_policy("user_1", enabled=True, allow_macros=False)
    assert enabled.enabled is True
    assert mgr.is_kind_allowed("user_1", LearningProposalKind.skill) is True
    assert mgr.is_kind_allowed("user_1", LearningProposalKind.macro) is False
    assert len(mgr.gate_traces("user_1", [{"task_id": "t1"}])) == 1

    disabled = mgr.set_policy("user_1", enabled=False)
    assert disabled.enabled is False
    assert mgr.gate_traces("user_1", [{"task_id": "t1"}]) == []
