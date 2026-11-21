"""Role-Based Access Control (RBAC) matrix and permission checks.

Callers: packages/orgs services, API dependencies, and unit tests.
Constraints: Active membership required; viewer cannot write; <= 280 LOC.
"""

from __future__ import annotations

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import ROLE_PERMISSIONS, Member, Permission, Role


def permissions_for_role(role: Role) -> frozenset[Permission]:
    """Return the immutable permission set granted to a role."""
    return ROLE_PERMISSIONS[role]


def has_permission(
    member: Member,
    permission: Permission,
    resource_owner_id: str | None = None,
) -> bool:
    """Return True if an active member holds the permission (or owns the resource)."""
    if member.status != "active":
        return False
    if permission in ROLE_PERMISSIONS[member.role]:
        return True
    if (
        resource_owner_id is not None
        and member.user_id == resource_owner_id
        and member.role != Role.viewer
        and permission
        in {Permission.tasks_read, Permission.tasks_write, Permission.tasks_cancel}
    ):
        return True
    return False


def require_permission(
    member: Member,
    permission: Permission,
    resource_owner_id: str | None = None,
) -> None:
    """Raise ORG_PERMISSION_DENIED if member lacks the requested permission."""
    if not has_permission(member, permission, resource_owner_id=resource_owner_id):
        raise AppError(
            ErrorCode.ORG_PERMISSION_DENIED,
            f"Role {member.role.value} lacks permission {permission.value}",
        )


__all__ = [
    "ROLE_PERMISSIONS",
    "has_permission",
    "permissions_for_role",
    "require_permission",
]
