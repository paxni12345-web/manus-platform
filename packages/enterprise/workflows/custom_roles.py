"""Custom RBAC role registry with permission catalog and conflict checks."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

KNOWN_PERMISSIONS: frozenset[str] = frozenset(
    {
        "agent:run",
        "agent:delete",
        "audit:read",
        "audit:export",
        "key:rotate",
        "key:revoke",
        "billing:read",
        "billing:approve",
        "billing:execute",
        "deploy:approve",
        "deploy:execute",
        "role:manage",
        "workspace:manage",
    }
)

CONFLICTING_PERMISSION_PAIRS: tuple[tuple[str, str], ...] = (
    ("deploy:execute", "deploy:approve"),
    ("billing:execute", "billing:approve"),
)


class RoleValidationError(ValueError):
    """Raised when a custom role references unknown or conflicting permissions."""


class CustomRole(BaseModel):
    """Organization-defined custom role with validated permissions."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    role_name: str
    permissions: frozenset[str] = Field(default_factory=frozenset)
    description: str = ""


class CustomRoleRegistry:
    """Manages custom roles and validates permission existence and conflicts."""

    def __init__(
        self,
        *,
        known_permissions: frozenset[str] = KNOWN_PERMISSIONS,
        conflicting_pairs: tuple[tuple[str, str], ...] = CONFLICTING_PERMISSION_PAIRS,
    ) -> None:
        self._known = known_permissions
        self._conflicts = conflicting_pairs
        self._roles: dict[tuple[str, str], CustomRole] = {}

    def create_role(
        self,
        org_id: str,
        role_name: str,
        permissions: set[str] | frozenset[str],
        *,
        description: str = "",
    ) -> CustomRole:
        """Create a validated custom role, rejecting unknown or conflicting perms."""
        perm_set = frozenset(permissions)
        if not perm_set:
            raise RoleValidationError(
                "Custom role must contain at least one permission"
            )
        unknown = perm_set - self._known
        if unknown:
            raise RoleValidationError(
                f"Unknown permissions rejected: {sorted(unknown)}"
            )
        for perm_a, perm_b in self._conflicts:
            if perm_a in perm_set and perm_b in perm_set:
                raise RoleValidationError(
                    f"Conflicting permissions in role {role_name!r}: "
                    f"{perm_a!r} and {perm_b!r}"
                )
        role = CustomRole(
            org_id=org_id,
            role_name=role_name,
            permissions=perm_set,
            description=description,
        )
        self._roles[(org_id, role_name)] = role
        return role

    def get_role(self, org_id: str, role_name: str) -> CustomRole | None:
        """Retrieve a custom role by org_id and role_name."""
        return self._roles.get((org_id, role_name))
