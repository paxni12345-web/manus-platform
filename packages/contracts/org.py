"""Organization, membership, RBAC roles/permissions, invitations, and OrgPolicy.

Callers: packages/orgs, db org_repo, API orgs/members/policies routers.
Constraints: Empty OrgPolicy resolves to safe defaults; version >= 1 for OCC.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final, Literal

from pydantic import BaseModel, EmailStr, Field

from packages.contracts.common import Money, UlidStr, UserId, UtcDateTime


class Role(StrEnum):
    """Organization membership role hierarchy."""

    owner = "owner"
    admin = "admin"
    member = "member"
    viewer = "viewer"


class Permission(StrEnum):
    """Fine-grained RBAC permissions evaluated against Role and OrgPolicy."""

    tasks_read = "tasks:read"
    tasks_write = "tasks:write"
    tasks_cancel = "tasks:cancel"
    org_read = "org:read"
    org_manage = "org:manage"
    members_manage = "members:manage"
    policy_manage = "policy:manage"
    connectors_manage = "connectors:manage"
    schedules_manage = "schedules:manage"


ROLE_PERMISSIONS: Final[dict[Role, frozenset[Permission]]] = {
    Role.owner: frozenset(Permission),
    Role.admin: frozenset(
        {
            Permission.tasks_read,
            Permission.tasks_write,
            Permission.tasks_cancel,
            Permission.org_read,
            Permission.members_manage,
            Permission.policy_manage,
            Permission.connectors_manage,
            Permission.schedules_manage,
        }
    ),
    Role.member: frozenset(
        {
            Permission.tasks_read,
            Permission.tasks_write,
            Permission.tasks_cancel,
            Permission.org_read,
            Permission.connectors_manage,
            Permission.schedules_manage,
        }
    ),
    Role.viewer: frozenset({Permission.tasks_read, Permission.org_read}),
}


class Organization(BaseModel):
    """Tenant organization entity."""

    id: UlidStr
    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9-]+$")
    plan_id: str = "free"
    created_at: UtcDateTime


class Member(BaseModel):
    """Organization membership binding a user to a role."""

    org_id: UlidStr
    user_id: UserId
    role: Role = Role.member
    status: Literal["active", "suspended"] = "active"

    def has_permission(self, permission: Permission) -> bool:
        """Return True if this active member's role grants the given permission."""
        if self.status != "active":
            return False
        return permission in ROLE_PERMISSIONS[self.role]


class Invitation(BaseModel):
    """Pending email invitation to join an organization."""

    id: UlidStr
    org_id: UlidStr
    email: EmailStr
    role: Role = Role.member
    expires_at: UtcDateTime
    token_hash: str = Field(min_length=1)


class OrgPolicy(BaseModel):
    """Organization security, tool, egress, budget, and retention policy."""

    allowed_tools: list[str] = Field(default_factory=list)
    denied_tools: list[str] = Field(default_factory=list)
    allowed_domains: list[str] = Field(default_factory=list)
    max_budget_per_task: Money | None = None
    retention_days: int = Field(default=90, ge=1, le=3650)
    require_approval_for: list[str] = Field(default_factory=lambda: ["high"])
    version: int = Field(default=1, ge=1)

    def is_tool_allowed(self, tool_name: str) -> bool:
        """Evaluate tool access: denied_tools wins; empty allowed_tools denies."""
        if tool_name in self.denied_tools:
            return False
        if not self.allowed_tools:
            return False
        return tool_name in self.allowed_tools

    def is_domain_allowed(self, domain: str) -> bool:
        """Evaluate outbound domain access: empty allowed_domains denies by default."""
        normalized = domain.strip().lower()
        return any(d.strip().lower() == normalized for d in self.allowed_domains)


__all__ = [
    "ROLE_PERMISSIONS",
    "Invitation",
    "Member",
    "OrgPolicy",
    "Organization",
    "Permission",
    "Role",
]
