"""Memory read, write, and delete access control enforcement.

Callers: MemoryService, retrieval, and user_memory forget/export.
Constraints: Cross-tenant/owner access raises AppError(AUTH_FORBIDDEN).
"""

from __future__ import annotations

from enum import StrEnum

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.memory import MemoryScope
from packages.memory.scopes import ScopeContext


class MemoryAction(StrEnum):
    """Operations governed by memory access control."""

    read = "read"
    write = "write"
    delete = "delete"


def check_memory_access(
    ctx: ScopeContext,
    *,
    scope: MemoryScope,
    owner_id: str,
    action: MemoryAction,
    is_org_admin: bool = False,
) -> None:
    """Verify ctx is authorized to perform action on (scope, owner_id)."""
    expected_owner = ctx.owner_id_for(scope)
    if expected_owner != owner_id:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            f"Forbidden memory {action.value} for scope={scope.value}",
            details={"scope": scope.value, "action": action.value},
        )
    if scope == MemoryScope.org and action in (MemoryAction.write, MemoryAction.delete):
        if not is_org_admin:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED,
                "Organization admin role required to modify org memory",
                details={"scope": scope.value, "action": action.value},
            )


__all__ = ["MemoryAction", "check_memory_access"]
