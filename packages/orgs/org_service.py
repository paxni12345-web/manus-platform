"""Organization lifecycle service: create, update, ownership transfer, soft delete.

Callers: apps/api/routers/orgs.py and unit tests.
Constraints: Transfer guarantees >= 1 active owner remains; <= 280 LOC.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from packages.contracts.common import UserId, new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Member, Organization, Permission, Role
from packages.orgs.rbac import require_permission


@dataclass(slots=True)
class OrgRecord:
    """In-memory / repository-agnostic organization state."""

    org: Organization
    deleted_at: datetime | None = None
    purge_at: datetime | None = None
    members: dict[str, Member] = field(default_factory=dict)


class OrgService:
    """Manages organization creation, updates, ownership transfer, and deletion."""

    def __init__(self) -> None:
        self._orgs: dict[str, OrgRecord] = {}

    def create_org(
        self,
        owner_user_id: str,
        name: str,
        slug: str,
        plan_id: str = "free",
    ) -> Organization:
        """Create a new organization with the creator assigned as active owner."""
        for rec in self._orgs.values():
            if rec.deleted_at is None and rec.org.slug == slug:
                raise AppError(
                    ErrorCode.VALIDATION_ERROR, f"Slug '{slug}' already in use"
                )
        org = Organization(
            id=new_ulid(),
            name=name,
            slug=slug,
            plan_id=plan_id,
            created_at=datetime.now(tz=UTC),
        )
        owner = Member(
            org_id=org.id,
            user_id=UserId(owner_user_id),
            role=Role.owner,
            status="active",
        )
        self._orgs[org.id] = OrgRecord(org=org, members={owner_user_id: owner})
        return org

    def get_org(self, org_id: str) -> Organization:
        """Return active organization or raise VALIDATION_ERROR if missing/deleted."""
        rec = self._get_record(org_id)
        return rec.org

    def get_members(self, org_id: str) -> list[Member]:
        """Return all members of an active organization."""
        return list(self._get_record(org_id).members.values())

    def update_org(
        self,
        org_id: str,
        actor: Member,
        *,
        name: str | None = None,
        plan_id: str | None = None,
    ) -> Organization:
        """Update organization name or plan after verifying org:manage permission."""
        require_permission(actor, Permission.org_manage)
        rec = self._get_record(org_id)
        updated = rec.org.model_copy(
            update={
                "name": name if name is not None else rec.org.name,
                "plan_id": plan_id if plan_id is not None else rec.org.plan_id,
            }
        )
        rec.org = updated
        return updated

    def transfer_ownership(
        self,
        org_id: str,
        actor: Member,
        new_owner_user_id: str,
    ) -> tuple[Member, Member]:
        """Transfer ownership to an active member while keeping >= 1 owner."""
        if actor.role != Role.owner or actor.status != "active":
            raise AppError(
                ErrorCode.ORG_PERMISSION_DENIED,
                "Only an active owner can transfer organization ownership",
            )
        rec = self._get_record(org_id)
        target = rec.members.get(new_owner_user_id)
        if target is None or target.status != "active":
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Target user must be an active member of the organization",
            )
        if target.user_id == actor.user_id:
            return actor, target
        promoted = target.model_copy(update={"role": Role.owner})
        demoted = actor.model_copy(update={"role": Role.admin})
        rec.members[promoted.user_id] = promoted
        rec.members[demoted.user_id] = demoted
        return demoted, promoted

    def soft_delete_org(
        self,
        org_id: str,
        actor: Member,
        *,
        grace_days: int = 30,
    ) -> datetime:
        """Soft-delete an organization and schedule hard purge."""
        require_permission(actor, Permission.org_manage)
        rec = self._get_record(org_id)
        now = datetime.now(tz=UTC)
        rec.deleted_at = now
        rec.purge_at = now + timedelta(days=grace_days)
        return rec.purge_at

    def _get_record(self, org_id: str) -> OrgRecord:
        rec = self._orgs.get(org_id)
        if rec is None or rec.deleted_at is not None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR, f"Organization '{org_id}' not found"
            )
        return rec


__all__ = ["OrgRecord", "OrgService"]
