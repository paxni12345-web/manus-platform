"""Unit tests for packages/agent_core/long_horizon/resume_policy.py."""

from __future__ import annotations

from packages.agent_core.long_horizon.resume_policy import (
    ResumeDecision,
    evaluate_resume_policy,
)


def test_resume_policy_requests_reauth_when_connector_expired() -> None:
    res = evaluate_resume_policy(
        sandbox_available=True,
        snapshot_available=True,
        connector_statuses={"gmail": False, "slack": True},
        required_connectors=["gmail", "slack"],
    )
    assert res.decision == ResumeDecision.reauth_required
    assert res.expired_connectors == ["gmail"]

    res_ok = evaluate_resume_policy(
        sandbox_available=True,
        snapshot_available=True,
        connector_statuses={"gmail": True},
        required_connectors=["gmail"],
    )
    assert res_ok.decision == ResumeDecision.allow
