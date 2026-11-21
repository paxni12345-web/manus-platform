"""Approval gate decision engine driven by RiskLevel, TaskMode, and user prefs.

Callers: agent_core tool_dispatcher/approval_gate and security barrel exports.
Constraints: High-risk actions unconditionally require explicit user approval.
"""

from __future__ import annotations

from pydantic import BaseModel

from packages.contracts.task import TaskMode
from packages.contracts.tool import RiskLevel


class ApprovalSettings(BaseModel):
    """Per-user approval preferences governing automatic execution."""

    auto_approve_low: bool = True
    auto_approve_medium: bool | None = None
    require_all: bool = False


class ApprovalPolicyDecision(BaseModel):
    """Decision record indicating whether user approval must be requested."""

    requires_approval: bool
    risk: RiskLevel
    reason: str


def evaluate_approval_policy(
    risk: RiskLevel,
    *,
    mode: TaskMode = TaskMode.fast,
    user_settings: ApprovalSettings | None = None,
    force_approval: bool = False,
    is_connector_write: bool = False,
) -> ApprovalPolicyDecision:
    """Determine whether execution must pause for explicit user approval."""
    prefs = user_settings or ApprovalSettings()

    if risk == RiskLevel.high:
        return ApprovalPolicyDecision(
            requires_approval=True,
            risk=risk,
            reason="High-risk actions always require explicit user approval.",
        )

    if force_approval or (is_connector_write and prefs.auto_approve_medium is False):
        return ApprovalPolicyDecision(
            requires_approval=True,
            risk=risk,
            reason="Security policy flagged this action for mandatory approval.",
        )

    if prefs.require_all:
        return ApprovalPolicyDecision(
            requires_approval=True,
            risk=risk,
            reason="User preference requires approval for all tool calls.",
        )

    if risk == RiskLevel.low:
        if prefs.auto_approve_low:
            return ApprovalPolicyDecision(
                requires_approval=False,
                risk=risk,
                reason="Low-risk action auto-approved by policy.",
            )
        return ApprovalPolicyDecision(
            requires_approval=True,
            risk=risk,
            reason="User disabled auto-approval for low-risk actions.",
        )

    if prefs.auto_approve_medium is not None:
        needs = not prefs.auto_approve_medium
        msg = (
            "User settings require approval for medium-risk actions."
            if needs
            else "User settings auto-approve medium-risk sandbox actions."
        )
        return ApprovalPolicyDecision(requires_approval=needs, risk=risk, reason=msg)

    if mode == TaskMode.deep:
        return ApprovalPolicyDecision(
            requires_approval=False,
            risk=risk,
            reason="Deep autonomous mode auto-approves medium-risk sandbox actions.",
        )

    return ApprovalPolicyDecision(
        requires_approval=False,
        risk=risk,
        reason="Sandboxed medium-risk action auto-approved in fast mode.",
    )


def requires_approval(
    risk: RiskLevel,
    *,
    mode: TaskMode = TaskMode.fast,
    user_settings: ApprovalSettings | None = None,
    force_approval: bool = False,
) -> bool:
    """Return True when the action must pause and ask the user for approval."""
    return evaluate_approval_policy(
        risk,
        mode=mode,
        user_settings=user_settings,
        force_approval=force_approval,
    ).requires_approval


__all__ = [
    "ApprovalPolicyDecision",
    "ApprovalSettings",
    "evaluate_approval_policy",
    "requires_approval",
]
