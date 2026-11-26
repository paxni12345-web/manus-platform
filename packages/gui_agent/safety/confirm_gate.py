"""Human-in-the-loop confirmation gate for high-risk GUI actions."""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import new_ulid
from packages.contracts.gui import GuiActionSpec
from packages.gui_agent.safety.action_policy import (
    ActionPolicyEvaluator,
    ActionRiskLevel,
)


class ConfirmDecision(StrEnum):
    """Decision returned by the approval flow."""

    approved = "approved"
    rejected = "rejected"
    timed_out = "timed_out"


class ConfirmRequest(BaseModel):
    """Payload presented to the user before executing a high-risk GUI action."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    request_id: str = Field(default_factory=new_ulid)
    session_id: str
    action: GuiActionSpec
    risk: ActionRiskLevel
    reason: str
    masked_screenshot_ref: str | None = None


class ConfirmOutcome(BaseModel):
    """Outcome of passing an action through the confirmation gate."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    permitted: bool
    decision: ConfirmDecision
    reason: str
    request: ConfirmRequest | None = None


@runtime_checkable
class ApprovalPort(Protocol):
    """Port connecting GUI confirmation requests to the platform approval flow."""

    async def request_approval(self, req: ConfirmRequest) -> ConfirmDecision:
        """Present the masked screenshot and action to the user and await decision."""


class ConfirmGate:
    """Enforces approval before executing high-risk GUI actions."""

    def __init__(
        self,
        approval_port: ApprovalPort,
        policy_evaluator: ActionPolicyEvaluator | None = None,
    ) -> None:
        self._approval_port = approval_port
        self._evaluator = policy_evaluator or ActionPolicyEvaluator()

    async def check_and_confirm(
        self,
        session_id: str,
        action: GuiActionSpec,
        *,
        target_label: str = "",
        window_title: str = "",
        masked_screenshot_ref: str | None = None,
    ) -> ConfirmOutcome:
        """Evaluate action risk and request user confirmation when required."""
        policy = self._evaluator.evaluate(
            action,
            target_label=target_label,
            window_title=window_title,
        )
        if policy.blocked:
            return ConfirmOutcome(
                permitted=False,
                decision=ConfirmDecision.rejected,
                reason=policy.reason,
            )

        if not policy.requires_approval:
            return ConfirmOutcome(
                permitted=True,
                decision=ConfirmDecision.approved,
                reason=policy.reason,
            )

        req = ConfirmRequest(
            session_id=session_id,
            action=action,
            risk=policy.risk,
            reason=policy.reason,
            masked_screenshot_ref=masked_screenshot_ref,
        )
        decision = await self._approval_port.request_approval(req)
        permitted = decision == ConfirmDecision.approved
        return ConfirmOutcome(
            permitted=permitted,
            decision=decision,
            reason=policy.reason if permitted else f"Action {decision.value}",
            request=req,
        )
