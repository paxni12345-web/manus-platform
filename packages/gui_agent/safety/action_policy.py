"""Risk classification and approval policy for GUI actions."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.contracts.gui import GuiActionKind, GuiActionSpec


class ActionRiskLevel(StrEnum):
    """Risk tier assigned to a proposed GUI action."""

    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class ActionPolicyResult(BaseModel):
    """Policy evaluation outcome for a GUI action."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    risk: ActionRiskLevel
    requires_approval: bool
    blocked: bool = False
    reason: str


_HIGH_RISK_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    ("delete_file", re.compile(r"\b(?:delete|remove|trash|erase|rm\s+-rf)\b", re.I)),
    (
        "send_email",
        re.compile(r"\b(?:send\s+email|send\s+message|submit\s+mail)\b", re.I),
    ),
    (
        "payment",
        re.compile(r"\b(?:pay\s+now|checkout|purchase|transfer\s+funds|wire)\b", re.I),
    ),
    (
        "install",
        re.compile(
            r"\b(?:install|uninstall|apt\s+install|brew\s+install|apk\s+install)\b",
            re.I,
        ),
    ),
    (
        "privilege",
        re.compile(r"\b(?:sudo|run\s+as\s+administrator|chmod\s+777)\b", re.I),
    ),
)

_CRITICAL_PATTERNS: Final[tuple[re.Pattern[str], ...]] = (
    re.compile(r"\b(?:format\s+disk|mkfs|dd\s+if=|wipe\s+all)\b", re.I),
)


class ActionPolicyEvaluator:
    """Classifies GUI actions into risk tiers and flags high-risk ones for approval."""

    def evaluate(
        self,
        action: GuiActionSpec,
        *,
        target_label: str = "",
        window_title: str = "",
    ) -> ActionPolicyResult:
        """Determine risk tier and whether explicit human approval is required."""
        context = " ".join(
            part
            for part in (
                action.text or "",
                action.target_ref or "",
                target_label,
                window_title,
            )
            if part
        )

        for pattern in _CRITICAL_PATTERNS:
            if pattern.search(context):
                return ActionPolicyResult(
                    risk=ActionRiskLevel.critical,
                    requires_approval=True,
                    blocked=True,
                    reason="Destructive system action is blocked by policy",
                )

        for label, pattern in _HIGH_RISK_PATTERNS:
            if pattern.search(context):
                return ActionPolicyResult(
                    risk=ActionRiskLevel.high,
                    requires_approval=True,
                    reason=f"High-risk action ({label}) requires human approval",
                )

        if action.kind == GuiActionKind.open_app:
            return ActionPolicyResult(
                risk=ActionRiskLevel.medium,
                requires_approval=False,
                reason="Application launch classified as medium risk",
            )

        if action.kind in (GuiActionKind.type, GuiActionKind.key) and action.text:
            return ActionPolicyResult(
                risk=ActionRiskLevel.medium,
                requires_approval=False,
                reason="Text or key input classified as medium risk",
            )

        return ActionPolicyResult(
            risk=ActionRiskLevel.low,
            requires_approval=False,
            reason="Routine GUI action",
        )
