"""Organization context extraction and membership verification middleware/dependency.

Callers: Org-scoped API routers (`orgs`, `members`, `policies`, `workspaces`).
Constraints: ADR-013 compliant; verifies membership & role cleanly; <110 LOC.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Role


@dataclass(frozen=True)
class OrgContext:
    """Resolved organization context for an authenticated API request."""

    org_id: str
    user_id: str
    role: Role


@dataclass
class OrgContextResolver:
    """Extracts `X-Org-Id` and verifies user membership via a lookup callback."""

    membership_lookup: Callable[[str, str], Role | None] = field(
        default=lambda _org_id, _user_id: None
    )

    def resolve(self, *, org_id: str | None, user_id: str) -> OrgContext:
        """Validate `org_id` header and verify membership for `user_id`."""
        cleaned = (org_id or "").strip()
        if not cleaned:
            raise AppError(ErrorCode.VALIDATION_ERROR, "Missing X-Org-Id header")
        role = self.membership_lookup(cleaned, user_id)
        if role is None:
            raise AppError(
                ErrorCode.AUTH_FORBIDDEN,
                f"User {user_id!r} is not a member of organization {cleaned!r}",
            )
        return OrgContext(org_id=cleaned, user_id=user_id, role=role)
