"""Unit tests for VerificationPolicy mandatory high-stakes and OrgPolicy gates."""

from __future__ import annotations

import pytest

from packages.agent_core.verify.policy import (
    MANDATORY_ACTION_TYPES,
    VerificationPolicy,
)
from packages.contracts.verify import CheckOutcome, Verdict


def _verdict(outcome: CheckOutcome) -> Verdict:
    return Verdict(overall=outcome, summary=f"verdict {outcome.value}")


@pytest.mark.parametrize("action", sorted(MANDATORY_ACTION_TYPES))
def test_mandatory_actions_require_pass_and_cannot_be_bypassed(action: str) -> None:
    policy = VerificationPolicy()
    assert policy.requires_mandatory_pass(action_types={action})

    blocked_fail = policy.enforce(
        _verdict(CheckOutcome.fail),
        action_types={action},
        allow_bypass=True,
    )
    assert blocked_fail.allowed is False
    assert blocked_fail.mandatory is True

    blocked_uncertain = policy.enforce(
        _verdict(CheckOutcome.uncertain),
        action_types={action},
        allow_bypass=True,
    )
    assert blocked_uncertain.allowed is False
    assert blocked_uncertain.mandatory is True

    allowed_pass = policy.enforce(
        _verdict(CheckOutcome.pass_),
        action_types={action},
    )
    assert allowed_pass.allowed is True
    assert allowed_pass.mandatory is True


def test_org_policy_mandate_cannot_be_bypassed() -> None:
    policy = VerificationPolicy()
    decision = policy.enforce(
        _verdict(CheckOutcome.uncertain),
        org_policy_required=True,
        allow_bypass=True,
    )
    assert decision.allowed is False
    assert decision.mandatory is True


def test_non_mandatory_action_allows_bypass_only_when_requested() -> None:
    policy = VerificationPolicy()
    blocked = policy.enforce(
        _verdict(CheckOutcome.uncertain),
        action_types={"read_file"},
        allow_bypass=False,
    )
    assert blocked.allowed is False
    assert blocked.mandatory is False

    bypassed = policy.enforce(
        _verdict(CheckOutcome.uncertain),
        action_types={"read_file"},
        allow_bypass=True,
    )
    assert bypassed.allowed is True
    assert bypassed.mandatory is False
