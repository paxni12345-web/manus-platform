"""Unit tests for GUI confirmation gate."""

from __future__ import annotations

from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.safety.confirm_gate import (
    ConfirmDecision,
    ConfirmGate,
    ConfirmRequest,
)


class _StubApprovalPort:
    def __init__(self, decision: ConfirmDecision) -> None:
        self.decision = decision
        self.requests: list[ConfirmRequest] = []

    async def request_approval(self, req: ConfirmRequest) -> ConfirmDecision:
        self.requests.append(req)
        return self.decision


async def test_rejected_action_is_not_permitted() -> None:
    port = _StubApprovalPort(ConfirmDecision.rejected)
    gate = ConfirmGate(approval_port=port)

    outcome = await gate.check_and_confirm(
        "sess-1",
        GuiActionSpec(kind=GuiActionKind.click, x=40, y=50),
        target_label="Delete file",
        masked_screenshot_ref="s3://masked/frame-1.png",
    )
    assert outcome.permitted is False
    assert outcome.decision == ConfirmDecision.rejected
    assert len(port.requests) == 1
    assert port.requests[0].masked_screenshot_ref == "s3://masked/frame-1.png"


async def test_approved_and_low_risk_actions_are_permitted() -> None:
    port = _StubApprovalPort(ConfirmDecision.approved)
    gate = ConfirmGate(approval_port=port)

    low_outcome = await gate.check_and_confirm(
        "sess-1",
        GuiActionSpec(kind=GuiActionKind.scroll, direction="down", amount=3),
    )
    assert low_outcome.permitted is True
    assert len(port.requests) == 0

    high_outcome = await gate.check_and_confirm(
        "sess-1",
        GuiActionSpec(kind=GuiActionKind.click, x=12, y=34),
        target_label="Install package",
    )
    assert high_outcome.permitted is True
    assert len(port.requests) == 1
