"""Risk classification and validation policy for spec-driven connector tools.

Callers: spec_engine schema/validator, SpecConnector, spec_lint.
Constraints: Rejects specs that downgrade DELETE/write/send tools to low or omit
requires_approval: true on high-risk operations.
"""

from __future__ import annotations

import re
from typing import Final

from packages.contracts.tool import RiskLevel

_RISK_ORDER: Final[dict[RiskLevel, int]] = {
    RiskLevel.low: 0,
    RiskLevel.medium: 1,
    RiskLevel.high: 2,
}

_HIGH_RISK_KEYWORDS: Final[re.Pattern[str]] = re.compile(
    r"(?:^|[_\-./])(delete|remove|destroy|send|pay|payment|transfer|charge|refund)(?:$|[_\-./])",
    re.IGNORECASE,
)
_MEDIUM_RISK_KEYWORDS: Final[re.Pattern[str]] = re.compile(
    r"(?:^|[_\-./])(create|update|write|upsert|post|edit|modify|add|set|patch|put)(?:$|[_\-./])",
    re.IGNORECASE,
)


class RiskPolicyError(ValueError):
    """Raised when a tool's declared risk or approval policy violates security rules."""


def _parse_risk(value: RiskLevel | str) -> RiskLevel:
    if isinstance(value, RiskLevel):
        return value
    try:
        return RiskLevel(value.lower())
    except ValueError as exc:
        raise RiskPolicyError(f"Unknown risk level: {value!r}") from exc


def minimum_risk_for_tool(method: str, name: str = "", path: str = "") -> RiskLevel:
    """Compute the minimum required RiskLevel from HTTP method, tool name, and path."""
    upper = method.upper().strip()
    combined = f"{name} {path}"
    if upper == "DELETE" or _HIGH_RISK_KEYWORDS.search(combined):
        return RiskLevel.high
    if upper in {"POST", "PUT", "PATCH"} or _MEDIUM_RISK_KEYWORDS.search(combined):
        return RiskLevel.medium
    return RiskLevel.low


def classify_tool_risk(
    method: str,
    *,
    name: str = "",
    path: str = "",
    explicit_risk: RiskLevel | str | None = None,
    requires_approval: bool | None = None,
) -> RiskLevel:
    """Validate and return the effective RiskLevel for a spec tool.

    Rules:
    - GET/HEAD/OPTIONS default to low unless overridden higher.
    - POST/PUT/PATCH/write default to medium.
    - DELETE/send/payment default to high.
    - Rejects specs declaring DELETE/write/send as low.
    - Rejects DELETE/send/payment without requires_approval=True.
    - Rejects write tools that explicitly set requires_approval=False.
    """
    min_risk = minimum_risk_for_tool(method, name=name, path=path)
    if explicit_risk is None:
        effective = min_risk
    else:
        effective = _parse_risk(explicit_risk)
        if _RISK_ORDER[effective] < _RISK_ORDER[min_risk]:
            raise RiskPolicyError(
                f"Tool {name or path!r} ({method.upper()}) cannot declare risk "
                f"{effective.value!r}; minimum required is {min_risk.value!r}"
            )

    if min_risk == RiskLevel.high and requires_approval is not True:
        raise RiskPolicyError(
            f"High-risk tool {name or path!r} ({method.upper()}) must set "
            "requires_approval: true"
        )
    if min_risk == RiskLevel.medium and requires_approval is False:
        raise RiskPolicyError(
            f"Write tool {name or path!r} ({method.upper()}) cannot set "
            "requires_approval: false"
        )
    if effective == RiskLevel.high and requires_approval is False:
        raise RiskPolicyError(
            f"High-risk tool {name or path!r} cannot disable requires_approval"
        )
    return effective


__all__ = ["RiskPolicyError", "classify_tool_risk", "minimum_risk_for_tool"]
