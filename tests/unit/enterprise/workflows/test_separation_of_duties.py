"""Unit tests for separation of duties (SoD) enforcement."""

from __future__ import annotations

import pytest

from packages.enterprise.workflows import (
    SeparationOfDutiesEnforcer,
    SodRule,
    SodViolationError,
)


def test_blocks_same_actor_performing_conflicting_actions() -> None:
    enforcer = SeparationOfDutiesEnforcer(
        [
            SodRule(
                rule_id="deploy-sod",
                action_a="author_deploy",
                action_b="approve_deploy",
            )
        ]
    )

    enforcer.enforce_action("org-1", "rel-42", "alice", "author_deploy")
    with pytest.raises(SodViolationError, match="deploy-sod"):
        enforcer.enforce_action("org-1", "rel-42", "alice", "approve_deploy")

    enforcer.enforce_action("org-1", "rel-42", "bob", "approve_deploy")
