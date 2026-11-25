"""Unit tests for EnterpriseRepository org isolation and RLS context."""

from __future__ import annotations

from typing import Any

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.models.approval_workflow import ApprovalRequestMultiModel  # noqa: F401
from packages.db.models.compliance_evidence import ComplianceEvidenceModel  # noqa: F401
from packages.db.models.dlp_policy import DlpFindingModel, DlpPolicyModel  # noqa: F401
from packages.db.models.key_config import OrgKeyConfigModel  # noqa: F401
from packages.db.models.legal_hold import HoldCustodianModel, LegalHoldModel  # noqa: F401
from packages.db.models.session_policy import (  # noqa: F401
    OrgIpAllowlistModel,
    OrgSessionPolicyModel,
)
from packages.db.models.siem_config import SiemConfigModel  # noqa: F401
from packages.db.repositories.enterprise_repo import EnterpriseRepository
from packages.db.repositories.org_repo import OrgRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_enterprise_repo_cross_org_isolation() -> None:
    """Verify org A cannot read or release org B's enterprise records."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            users = UserRepository(session)
            owner_a = await users.upsert_from_oauth(
                provider="google", subject="ent-a", email="a@ex.com", name="Owner A"
            )
            owner_b = await users.upsert_from_oauth(
                provider="google", subject="ent-b", email="b@ex.com", name="Owner B"
            )
            orgs = OrgRepository(session)
            org_a = await orgs.create_org(
                name="Org A", slug="org-a", owner_user_id=owner_a.id
            )
            org_b = await orgs.create_org(
                name="Org B", slug="org-b", owner_user_id=owner_b.id
            )

            repo = EnterpriseRepository(session)
            await repo.upsert_dlp_policy(
                org_a.id, {"default_action": "block"}, updated_by=owner_a.id
            )
            assert await repo.get_dlp_policy(org_b.id) is None

            hold_a = await repo.create_legal_hold(
                org_a.id, scope={"users": [owner_a.id]}, created_by=owner_a.id
            )
            assert await repo.list_legal_holds(org_b.id) == []
            with pytest.raises(AppError) as exc_info:
                await repo.release_legal_hold(org_b.id, hold_a.id)
            assert exc_info.value.code == ErrorCode.NOT_FOUND_TASK

            req = await repo.create_approval_request(
                org_a.id, action="revoke_key", requested_by=owner_a.id, required=2
            )
            with pytest.raises(AppError) as self_approve:
                await repo.approve_request(org_a.id, req.id, approver_id=owner_a.id)
            assert self_approve.value.code == ErrorCode.ORG_PERMISSION_DENIED
            with pytest.raises(AppError) as cross_approve:
                await repo.approve_request(org_b.id, req.id, approver_id=owner_b.id)
            assert cross_approve.value.code == ErrorCode.NOT_FOUND_TASK
            await session.commit()
    finally:
        await close_engine(engine)


@pytest.mark.asyncio
async def test_enterprise_repo_sets_pg_rls_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify set_org_context executes PG set_config for tenant RLS."""
    executed: list[tuple[str, dict[str, Any]]] = []

    class _FakeSession:
        async def execute(
            self, stmt: Any, params: dict[str, Any] | None = None
        ) -> None:
            executed.append((str(stmt), params or {}))

    monkeypatch.setattr(
        "packages.db.repositories.enterprise_repo.is_postgresql", lambda _s: True
    )
    repo = EnterpriseRepository(_FakeSession())  # type: ignore[arg-type]
    await repo.set_org_context("org-123", bypass_rls=False)
    assert len(executed) == 2
    assert executed[0][1] == {"val": "org-123"}
    assert executed[1][1] == {"val": "false"}
