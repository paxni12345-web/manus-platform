"""Mandatory verification policy for high-stakes actions and OrgPolicy mandates.

Callers: Task completion gate, action policy enforcement, unit tests.
Constraints: external_send, finance, deploy_code, and OrgPolicy mandates
require CheckOutcome.pass_ and cannot be bypassed.
"""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.contracts.verify import CheckOutcome, Verdict

MANDATORY_ACTION_TYPES: Final[frozenset[str]] = frozenset(
    {"external_send", "finance", "deploy_code"}
)


class PolicyDecision(BaseModel):
    """Result of evaluating VerificationPolicy against a Verdict."""

    model_config = ConfigDict(frozen=True)

    allowed: bool
    mandatory: bool
    reason: str


class VerificationPolicy:
    """Enforces mandatory verifier pass for high-stakes actions and org mandates."""

    def __init__(
        self,
        *,
        mandatory_actions: AbstractSet[str] = MANDATORY_ACTION_TYPES,
    ) -> None:
        self._mandatory_actions = frozenset(mandatory_actions)

    def requires_mandatory_pass(
        self,
        *,
        action_types: AbstractSet[str] = frozenset(),
        org_policy_required: bool = False,
    ) -> bool:
        """Return True if any action type or OrgPolicy mandates verifier pass."""
        if org_policy_required:
            return True
        return bool(self._mandatory_actions.intersection(action_types))

    def enforce(
        self,
        verdict: Verdict,
        *,
        action_types: AbstractSet[str] = frozenset(),
        org_policy_required: bool = False,
        allow_bypass: bool = False,
    ) -> PolicyDecision:
        """Enforce verification policy; mandatory gates cannot be bypassed."""
        mandatory = self.requires_mandatory_pass(
            action_types=action_types,
            org_policy_required=org_policy_required,
        )
        if mandatory:
            if verdict.overall == CheckOutcome.pass_:
                return PolicyDecision(
                    allowed=True,
                    mandatory=True,
                    reason="Mandatory verification passed.",
                )
            return PolicyDecision(
                allowed=False,
                mandatory=True,
                reason=(
                    f"Mandatory verification gate blocked completion: "
                    f"verdict is {verdict.overall.value} (cannot bypass)."
                ),
            )

        if verdict.overall == CheckOutcome.pass_:
            return PolicyDecision(
                allowed=True,
                mandatory=False,
                reason="Verification passed.",
            )
        if allow_bypass:
            return PolicyDecision(
                allowed=True,
                mandatory=False,
                reason="Non-mandatory verification bypassed by caller.",
            )
        return PolicyDecision(
            allowed=False,
            mandatory=False,
            reason=f"Verification did not pass: verdict is {verdict.overall.value}.",
        )


__all__ = ["MANDATORY_ACTION_TYPES", "PolicyDecision", "VerificationPolicy"]
