"""Async repository for organizations, RBAC members, invitations, and policies.

Callers: API orgs/members/invitations/policies routers, PolicyEvaluator, UnitOfWork.
Constraints: Policy updates enforce optimistic concurrency via version check.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Role
from packages.db.models.invitation import InvitationModel
from packages.db.models.member import MemberModel
from packages.db.models.org_policy import OrgPolicyModel
from packages.db.models.organization import OrganizationModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount, ensure_utc


class OrgRepository(BaseRepo[OrganizationModel]):
    """Repository managing multi-tenant organizations, RBAC, and policies."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, OrganizationModel)

    async def create_org(
        self,
        *,
        name: str,
        slug: str,
        owner_user_id: str,
        plan_id: str = "free",
        org_id: str | None = None,
    ) -> OrganizationModel:
        """Create an organization, its owner membership, and default policy."""
        oid = org_id or new_ulid()
        org = OrganizationModel(
            id=oid, name=name.strip(), slug=slug.strip().lower(), plan_id=plan_id
        )
        try:
            async with self.session.begin_nested():
                self.session.add(org)
                await self.session.flush()
        except IntegrityError as exc:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Organization slug '{slug}' already exists",
            ) from exc

        self.session.add(
            MemberModel(
                org_id=oid,
                user_id=owner_user_id,
                role=Role.owner.value,
                status="active",
            )
        )
        self.session.add(
            OrgPolicyModel(org_id=oid, policy={}, version=1, updated_by=owner_user_id)
        )
        await self.session.flush()
        return org

    async def get_by_slug(self, slug: str) -> OrganizationModel | None:
        """Fetch an organization by its unique slug."""
        stmt = select(OrganizationModel).where(
            OrganizationModel.slug == slug.strip().lower()
        )
        return await self.session.scalar(stmt)

    async def add_member(
        self,
        *,
        org_id: str,
        user_id: str,
        role: str = Role.member.value,
    ) -> MemberModel:
        """Add a user to an organization with the specified role."""
        member = MemberModel(org_id=org_id, user_id=user_id, role=role, status="active")
        self.session.add(member)
        await self.session.flush()
        return member

    async def get_member(self, org_id: str, user_id: str) -> MemberModel | None:
        """Fetch membership for (org_id, user_id)."""
        return await self.session.get(MemberModel, (org_id, user_id))

    async def list_members(self, org_id: str) -> list[MemberModel]:
        """List all members of an organization."""
        stmt = (
            select(MemberModel)
            .where(MemberModel.org_id == org_id)
            .order_by(MemberModel.created_at.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def update_member_role(self, *, org_id: str, user_id: str, role: str) -> bool:
        """Update a member's RBAC role."""
        stmt = (
            update(MemberModel)
            .where(MemberModel.org_id == org_id, MemberModel.user_id == user_id)
            .values(role=role)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def remove_member(self, *, org_id: str, user_id: str) -> bool:
        """Remove a user from an organization."""
        stmt = delete(MemberModel).where(
            MemberModel.org_id == org_id, MemberModel.user_id == user_id
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def create_invitation(
        self,
        *,
        org_id: str,
        email: str,
        role: str,
        token_hash: str,
        expires_at: datetime,
        invitation_id: str | None = None,
    ) -> InvitationModel:
        """Create a pending email invitation storing only token_hash."""
        inv = InvitationModel(
            id=invitation_id or new_ulid(),
            org_id=org_id,
            email=email.strip().lower(),
            role=role,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.session.add(inv)
        await self.session.flush()
        return inv

    async def accept_invitation(
        self, *, token_hash: str, user_id: str, now: datetime | None = None
    ) -> MemberModel:
        """Validate and accept an invitation token, adding the user as a member."""
        current = now or utc_now()
        stmt = select(InvitationModel).where(InvitationModel.token_hash == token_hash)
        inv = await self.session.scalar(stmt)
        if inv is None or inv.accepted_at is not None:
            raise AppError(
                ErrorCode.ORG_INVITATION_INVALID, "Invitation is invalid or used"
            )
        if ensure_utc(inv.expires_at) <= ensure_utc(current):
            raise AppError(ErrorCode.ORG_INVITATION_INVALID, "Invitation has expired")
        inv.accepted_at = current
        existing = await self.get_member(inv.org_id, user_id)
        if existing is not None:
            return existing
        return await self.add_member(org_id=inv.org_id, user_id=user_id, role=inv.role)

    async def get_policy(self, org_id: str) -> OrgPolicyModel | None:
        """Fetch the organization's policy record."""
        return await self.session.get(OrgPolicyModel, org_id)

    async def put_policy(
        self,
        *,
        org_id: str,
        policy: dict[str, Any],
        expected_version: int,
        updated_by: str | None = None,
    ) -> OrgPolicyModel:
        """Update org policy with optimistic concurrency version check."""
        stmt = (
            update(OrgPolicyModel)
            .where(
                OrgPolicyModel.org_id == org_id,
                OrgPolicyModel.version == expected_version,
            )
            .values(
                policy=dict(policy),
                version=expected_version + 1,
                updated_by=updated_by,
                updated_at=utc_now(),
            )
            .execution_options(synchronize_session=False)
        )
        updated = cursor_rowcount(await self.session.execute(stmt))
        if updated == 0:
            raise AppError(
                ErrorCode.ORG_POLICY_CONFLICT,
                "Organization policy was modified concurrently",
            )
        refreshed = await self.session.get(OrgPolicyModel, org_id)
        if refreshed is None:
            raise AppError(
                ErrorCode.ORG_POLICY_CONFLICT,
                "Organization policy not found",
            )
        return refreshed


__all__ = ["OrgRepository"]
