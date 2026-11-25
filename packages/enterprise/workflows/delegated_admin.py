"""Scoped delegated administration for workspaces and teams."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DelegatedScopeError(PermissionError):
    """Raised when a delegated admin acts outside their assigned scope."""


class AdminScope(BaseModel):
    """Delegated admin assignment bound to a single workspace or team."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    org_id: str
    admin_id: str
    scope_type: Literal["workspace", "team"]
    scope_id: str
    permissions: frozenset[str] = Field(default_factory=frozenset)
    granted_by: str


class DelegatedAdminManager:
    """Enforces workspace/team boundaries for delegated administrators."""

    def __init__(self) -> None:
        self._grants: list[AdminScope] = []

    def grant_scope(self, scope: AdminScope) -> AdminScope:
        """Register a delegated admin scope."""
        if not scope.permissions:
            raise ValueError(
                "Delegated admin scope must include at least one permission"
            )
        self._grants.append(scope)
        return scope

    def check_access(
        self,
        org_id: str,
        admin_id: str,
        scope_type: Literal["workspace", "team"],
        scope_id: str,
        permission: str,
    ) -> bool:
        """Return True if admin_id holds permission for the exact scope."""
        return any(
            g.org_id == org_id
            and g.admin_id == admin_id
            and g.scope_type == scope_type
            and g.scope_id == scope_id
            and permission in g.permissions
            for g in self._grants
        )

    def enforce_access(
        self,
        org_id: str,
        admin_id: str,
        scope_type: Literal["workspace", "team"],
        scope_id: str,
        permission: str,
    ) -> None:
        """Enforce delegated scope, raising DelegatedScopeError if unauthorized."""
        if not self.check_access(org_id, admin_id, scope_type, scope_id, permission):
            raise DelegatedScopeError(
                f"Admin {admin_id!r} lacks {permission!r} on "
                f"{scope_type}:{scope_id} in org={org_id}"
            )
