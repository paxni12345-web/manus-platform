"""Unit tests for GUI action risk classification policy."""

from __future__ import annotations

from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.safety.action_policy import (
    ActionPolicyEvaluator,
    ActionRiskLevel,
)


def test_high_risk_actions_require_approval_and_do_not_run_unapproved() -> None:
    evaluator = ActionPolicyEvaluator()

    delete_res = evaluator.evaluate(
        GuiActionSpec(kind=GuiActionKind.click, x=100, y=200),
        target_label="Delete file permanently",
    )
    assert delete_res.risk == ActionRiskLevel.high
    assert delete_res.requires_approval is True
    assert delete_res.blocked is False

    email_res = evaluator.evaluate(
        GuiActionSpec(kind=GuiActionKind.click, target_ref="btn-send"),
        target_label="Send email to all customers",
    )
    assert email_res.risk == ActionRiskLevel.high
    assert email_res.requires_approval is True

    critical_res = evaluator.evaluate(
        GuiActionSpec(kind=GuiActionKind.type, text="mkfs.ext4 /dev/sda1"),
    )
    assert critical_res.risk == ActionRiskLevel.critical
    assert critical_res.blocked is True

    safe_res = evaluator.evaluate(
        GuiActionSpec(kind=GuiActionKind.click, x=10, y=20),
        target_label="Open View Menu",
    )
    assert safe_res.risk == ActionRiskLevel.low
    assert safe_res.requires_approval is False
