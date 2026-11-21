"""Organization membership management: add, remove, and role updates.

Callers: apps/api/routers/members.py and unit tests.
Constraints: Never remove or demote the last active owner; <= 280 LOC.
"""

from __future__ import annotations

from packages.contracts.common import UserId
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Permission, Role
from packages.orgs.rbac import require_permission


class MemberService:
    """Manages membership lifecycle and last-owner protection."""

    def __init__(self, initial_members: list[Member] | None = None) -> None:
        self._members: dict[tuple[str, str], Member] = {
            (m.org_id, m.user_id): m for m in (initial_members or [])
        }

    def list_members(self, org_id: str) -> list[Member]:
        """Return all members belonging to org_id."""
        return [m for (oid, _), m in self._members.items() if oid == org_id]

    def add_member(
        self,
        org_id: str,
        actor: Member,
        user_id: str,
        role: Role = Role.member,
    ) -> Member:
        """Add a new active member to the organization."""
        require_permission(actor, Permission.members_manage)
        if role == Role.owner and actor.role != Role.owner:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED, "Only owners can add another owner"
            )
        key = (org_id, user_id)
        if key in self._members:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"User '{user_id}' is already a member"
            )
        member = Member(
            org_id=org_id, user_id=UserId(user_id), role=role, status="active"
        )
        self._members[key] = member
        return member

    def change_role(
        self,
        org_id: str,
        actor: Member,
        target_user_id: str,
        new_role: Role,
    ) -> Member:
        """Update a member's role while preserving at least one active owner."""
        require_permission(actor, Permission.members_manage)
        key = (org_id, target_user_id)
        target = self._members.get(key)
        if target is None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"Member '{target_user_id}' not found"
            )
        if new_role == Role.owner and actor.role != Role.owner:
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED, "Only owners can promote to owner"
            )
        if (
            target.role == Role.owner
            and new_role != Role.owner
            and self._owner_count(org_id) <= 1
        ):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Cannot demote the last active owner"
            )
        updated = target.model_copy(update={"role": new_role})
        self._members[key] = updated
        return updated

    def remove_member(self, org_id: str, actor: Member, target_user_id: str) -> None:
        """Remove a member unless they are the last active owner."""
        require_permission(actor, Permission.members_manage)
        key = (org_id, target_user_id)
        target = self._members.get(key)
        if target is None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"Member '{target_user_id}' not found"
            )
        if (
            target.role == Role.owner
            and target.status == "active"
            and self._owner_count(org_id) <= 1
        ):
            raise AppError(
                ErrorCode.VALIDATION_ERROR, "Cannot remove the last active owner"
            )
        del self._members[key]

    def _owner_count(self, org_id: str) -> int:
        return sum(
            1
            for (oid, _), m in self._members.items()
            if oid == org_id and m.role == Role.owner and m.status == "active"
        )


__all__ = ["MemberService"]
