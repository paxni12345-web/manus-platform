"""Skill permission evaluation against OrgPolicy and explicit user approval.

Callers: packages/skills/installer.py, list_skills/tool.py, and unit tests.
Constraints: Requested tools/network/connectors checked against OrgPolicy; <= 280 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import OrgPolicy
from packages.contracts.skill import SkillPermissions


@dataclass(frozen=True, slots=True)
class PermissionCheckResult:
    """Outcome of checking SkillPermissions against OrgPolicy and user consent."""

    allowed: bool
    requires_approval: bool = False
    denied_reasons: list[str] = field(default_factory=list)


def check_skill_permissions(
    requested: SkillPermissions,
    policy: OrgPolicy | None = None,
    *,
    user_approved: bool = False,
) -> PermissionCheckResult:
    """Compare requested skill capabilities against OrgPolicy and user approval."""
    reasons: list[str] = []
    if policy is not None:
        for tool_name in requested.tools:
            if not policy.is_tool_allowed(tool_name):
                reasons.append(f"tool '{tool_name}' denied by org policy")
        for domain in requested.network:
            if not policy.is_domain_allowed(domain):
                reasons.append(f"domain '{domain}' denied by org policy")

    if reasons:
        return PermissionCheckResult(allowed=False, denied_reasons=reasons)

    has_elevated = bool(requested.network or requested.connectors)
    if has_elevated and not user_approved:
        return PermissionCheckResult(allowed=False, requires_approval=True)

    return PermissionCheckResult(allowed=True)


def require_skill_permissions(
    requested: SkillPermissions,
    policy: OrgPolicy | None = None,
    *,
    user_approved: bool = False,
) -> None:
    """Raise SKILL_POLICY_REJECTED if permissions are denied or lack user approval."""
    res = check_skill_permissions(requested, policy, user_approved=user_approved)
    if not res.allowed:
        detail = (
            "; ".join(res.denied_reasons)
            if res.denied_reasons
            else "user approval required for network or connector permissions"
        )
        raise AppError(ErrorCode.SKILL_POLICY_REJECTED, detail)


__all__ = [
    "PermissionCheckResult",
    "check_skill_permissions",
    "require_skill_permissions",
]
