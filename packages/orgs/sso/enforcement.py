"""Organization SSO enforcement policy and owner break-glass bypass.

Callers: apps/api/routers/sso.py, auth login middleware, unit tests.
Constraints: When SSO is enforced, personal OAuth/password logins are blocked for org
members, while active owners retain break-glass recovery access.
"""

from __future__ import annotations

from typing import Final

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Permission, Role
from packages.orgs.rbac import require_permission

SSO_AUTH_METHODS: Final[frozenset[str]] = frozenset({"sso", "oidc", "saml"})


class SsoEnforcementService:
    """Manages per-org `sso_enforced` flag and validates login auth methods."""

    def __init__(self) -> None:
        self._enforced: dict[str, bool] = {}

    def set_enforced(self, org_id: str, actor: Member, enforced: bool) -> bool:
        """Enable or disable SSO enforcement for `org_id` (requires `org:manage`)."""
        require_permission(actor, Permission.org_manage)
        self._enforced[org_id] = enforced
        return enforced

    def is_enforced(self, org_id: str) -> bool:
        """Return True if SSO enforcement is enabled for `org_id`."""
        return self._enforced.get(org_id, False)

    def check_login_allowed(
        self,
        org_id: str,
        *,
        member: Member,
        auth_method: str,
        break_glass: bool = False,
    ) -> None:
        """Enforce SSO-only access when enabled, allowing owner break-glass bypass."""
        if member.status != "active":
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN, "Organization membership is suspended."
            )
        if not self.is_enforced(org_id):
            return
        method = auth_method.strip().lower()
        if method in SSO_AUTH_METHODS:
            return
        if break_glass and member.role == Role.owner:
            return
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            f"Organization {org_id} enforces SSO; '{auth_method}' login is disabled.",
        )


__all__ = ["SSO_AUTH_METHODS", "SsoEnforcementService"]
