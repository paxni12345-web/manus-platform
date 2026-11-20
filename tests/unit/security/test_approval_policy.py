"""Unit tests for `packages/security/approval_policy.py`.

Verifies that RiskLevel.high ALWAYS triggers approval regardless of task mode
or user auto-approve settings, while low/medium follow settings and overrides.
"""

from __future__ import annotations

import pytest

from packages.contracts.task import TaskMode
from packages.contracts.tool import RiskLevel
from packages.security.approval_policy import (
    ApprovalSettings,
    evaluate_approval_policy,
    requires_approval,
)

pytestmark = [pytest.mark.unit, pytest.mark.security]


@pytest.mark.parametrize("mode", [TaskMode.fast, TaskMode.deep])
@pytest.mark.parametrize(
    "settings",
    [
        None,
        ApprovalSettings(
            auto_approve_low=True, auto_approve_medium=True, require_all=False
        ),
        ApprovalSettings(
            auto_approve_low=False, auto_approve_medium=False, require_all=True
        ),
    ],
)
def test_high_risk_always_requires_approval(
    mode: TaskMode, settings: ApprovalSettings | None
) -> None:
    """High-risk operations can never bypass user approval under any mode or setting."""
    decision = evaluate_approval_policy(
        RiskLevel.high, mode=mode, user_settings=settings
    )
    assert decision.requires_approval is True
    assert decision.risk == RiskLevel.high
    assert requires_approval(RiskLevel.high, mode=mode, user_settings=settings) is True


def test_low_and_medium_risk_follow_settings_and_force_flag() -> None:
    """Low/medium defaults auto-approve, while require_all and force_approval pause."""
    assert requires_approval(RiskLevel.low, mode=TaskMode.fast) is False
    assert requires_approval(RiskLevel.medium, mode=TaskMode.fast) is False
    assert requires_approval(RiskLevel.medium, mode=TaskMode.deep) is False

    strict = ApprovalSettings(auto_approve_low=False, auto_approve_medium=False)
    assert requires_approval(RiskLevel.low, user_settings=strict) is True
    assert requires_approval(RiskLevel.medium, user_settings=strict) is True

    require_all = ApprovalSettings(require_all=True)
    assert requires_approval(RiskLevel.low, user_settings=require_all) is True
    assert requires_approval(RiskLevel.medium, user_settings=require_all) is True

    assert requires_approval(RiskLevel.low, force_approval=True) is True
