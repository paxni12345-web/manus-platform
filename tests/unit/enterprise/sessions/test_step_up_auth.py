"""Unit tests for step-up re-authentication gate."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.enterprise import SessionPolicy
from packages.enterprise.sessions import (
    RiskyAction,
    StepUpAuthGate,
    StepUpRequiredError,
)


def test_risky_action_blocked_without_step_up_verification() -> None:
    policy = SessionPolicy(org_id="org-1", require_step_up_for_risky=True)
    gate = StepUpAuthGate(grant_ttl_seconds=300)
    t0 = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)

    with pytest.raises(StepUpRequiredError, match="Step-up authentication required"):
        gate.require_step_up(policy, "sess-1", RiskyAction.revoke_key, now=t0)

    challenge = gate.issue_challenge("sess-1", "user-1", RiskyAction.revoke_key, now=t0)
    with pytest.raises(StepUpRequiredError):
        gate.require_step_up(policy, "sess-1", RiskyAction.revoke_key, now=t0)

    gate.verify_challenge(challenge.challenge_id, method="webauthn", now=t0)
    verified = gate.require_step_up(
        policy, "sess-1", RiskyAction.revoke_key, now=t0 + timedelta(seconds=60)
    )
    assert verified is not None
    assert verified.method == "webauthn"

    with pytest.raises(StepUpRequiredError):
        gate.require_step_up(
            policy, "sess-1", RiskyAction.revoke_key, now=t0 + timedelta(seconds=301)
        )
