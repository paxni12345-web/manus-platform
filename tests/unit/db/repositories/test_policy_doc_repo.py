"""Unit tests for `packages.db.repositories.policy_doc_repo`.

Callers: Pytest B624 unit test suite.
Constraints: Verifies versioned CRUD, rollback, canary events, and org isolation.
"""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.security_ext2 import CanaryKind
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models.organization import OrganizationModel
from packages.db.models.policy_doc import CanaryEventModel, OrgPolicyDocModel
from packages.db.models.user import UserModel
from packages.db.repositories.policy_doc_repo import PolicyDocRepository


@pytest.mark.asyncio
async def test_policy_doc_repo_versioning_rollback_and_org_isolation() -> None:
    """Verify monotonic versioning, rollback, canary events, and org isolation."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        tables = OrgPolicyDocModel.metadata.tables
        await conn.run_sync(
            lambda sync_conn: OrgPolicyDocModel.metadata.create_all(
                sync_conn,
                tables=[
                    tables[UserModel.__tablename__],
                    tables[OrganizationModel.__tablename__],
                    tables[OrgPolicyDocModel.__tablename__],
                    tables[CanaryEventModel.__tablename__],
                ],
            )
        )
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            session.add(
                UserModel(
                    id="u-admin",
                    email="admin@org-a.local",
                    name="Admin",
                )
            )
            session.add(OrganizationModel(id="org-a", name="Org A", slug="org-a"))
            session.add(OrganizationModel(id="org-b", name="Org B", slug="org-b"))
            await session.flush()

            repo = PolicyDocRepository(session)
            v1 = await repo.create_version(
                org_id="org-a",
                source="deny tool deploy_site\n",
                created_by="u-admin",
                status="active",
            )
            assert v1.version == 1
            assert v1.status == "active"

            v2 = await repo.create_version(
                org_id="org-a",
                source="ask tool send_email when tainted\n",
                created_by="u-admin",
                status="active",
            )
            assert v2.version == 2
            active = await repo.get_active(org_id="org-a")
            assert active is not None and active.version == 2

            v1_reloaded = await repo.get_version(org_id="org-a", version=1)
            assert v1_reloaded is not None and v1_reloaded.status == "archived"

            v3 = await repo.rollback(
                org_id="org-a", target_version=1, created_by="u-admin"
            )
            assert v3.version == 3
            assert v3.status == "active"
            assert v3.source == "deny tool deploy_site\n"

            # Cross-org isolation: org-b must not see or mutate org-a versions
            assert await repo.get_version(org_id="org-b", version=1) is None
            assert await repo.get_active(org_id="org-b") is None
            assert await repo.list_versions(org_id="org-b") == []

            with pytest.raises(AppError) as err_act:
                await repo.activate_version(org_id="org-b", version=1)
            assert err_act.value.code == ErrorCode.NOT_FOUND_TASK

            with pytest.raises(AppError) as err_rb:
                await repo.rollback(
                    org_id="org-b", target_version=1, created_by="u-admin"
                )
            assert err_rb.value.code == ErrorCode.NOT_FOUND_TASK

            # Canary events remain strictly isolated per org
            await repo.record_canary_event(
                org_id="org-a",
                kind=CanaryKind.token,
                ref_hash="sha256:abcdef1234",
                sink="http_egress",
            )
            await session.commit()

            events_a = await repo.list_canary_events(org_id="org-a")
            events_b = await repo.list_canary_events(org_id="org-b")
            assert len(events_a) == 1
            assert events_a[0].kind == "token"
            assert events_b == []
    finally:
        await close_engine(engine)
