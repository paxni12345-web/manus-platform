"""Unit tests for `packages.db.repositories.org_repo`."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.org import Role
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.org_repo import OrgRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_org_repo_rbac_invitations_and_policy_optimistic_concurrency() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            users = UserRepository(session)
            owner = await users.upsert_from_oauth(
                provider="google",
                subject="org-1",
                email="owner@example.com",
                name="Owner",
            )
            invitee = await users.upsert_from_oauth(
                provider="google",
                subject="org-2",
                email="invitee@example.com",
                name="Invitee",
            )

            orgs = OrgRepository(session)
            org = await orgs.create_org(
                name="Acme Corp", slug="acme", owner_user_id=owner.id
            )
            inv = await orgs.create_invitation(
                org_id=org.id,
                email="invitee@example.com",
                role=Role.admin.value,
                token_hash="h" * 64,
                expires_at=utc_now() + timedelta(days=1),
            )
            assert inv.org_id == org.id

            member = await orgs.accept_invitation(
                token_hash="h" * 64, user_id=invitee.id
            )
            assert member.role == Role.admin.value
            assert len(await orgs.list_members(org.id)) == 2

            updated = await orgs.put_policy(
                org_id=org.id,
                policy={"allowed_tools": ["web_search"]},
                expected_version=1,
                updated_by=owner.id,
            )
            assert updated.version == 2

            with pytest.raises(AppError) as exc_info:
                await orgs.put_policy(
                    org_id=org.id,
                    policy={"allowed_tools": []},
                    expected_version=1,
                    updated_by=invitee.id,
                )
            assert exc_info.value.code == ErrorCode.ORG_POLICY_CONFLICT
            await session.commit()
    finally:
        await close_engine(engine)
