"""Organization RBAC permission definitions and uniqueness helpers.

Callers: packages/orgs/rbac.py, API routers, and unit tests.
Constraints: Reuses canonical Permission enum from contracts/org.py; <= 280 LOC.
"""

from __future__ import annotations

from typing import Final

from packages.contracts.org import Permission

ALL_PERMISSIONS: Final[tuple[Permission, ...]] = tuple(Permission)

WRITE_PERMISSIONS: Final[frozenset[Permission]] = frozenset(
    {
        Permission.tasks_write,
        Permission.tasks_cancel,
        Permission.org_manage,
        Permission.members_manage,
        Permission.policy_manage,
        Permission.connectors_manage,
        Permission.schedules_manage,
    }
)

READ_PERMISSIONS: Final[frozenset[Permission]] = frozenset(
    {
        Permission.tasks_read,
        Permission.org_read,
    }
)


def assert_unique_permissions() -> None:
    """Verify no duplicate permission string values exist."""
    values = [perm.value for perm in Permission]
    if len(values) != len(set(values)):
        raise ValueError("Duplicate permission values detected")


__all__ = [
    "ALL_PERMISSIONS",
    "Permission",
    "READ_PERMISSIONS",
    "WRITE_PERMISSIONS",
    "assert_unique_permissions",
]
