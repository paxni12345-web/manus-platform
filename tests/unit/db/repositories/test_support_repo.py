"""Unit tests for SupportRepository: impersonation requires reason & expiry."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.models.support_case import (  # noqa: F401
    ImpersonationSessionModel,
    SupportCaseModel,
)
from packages.db.repositories.org_repo import OrgRepository
from packages.db.repositories.support_repo import SupportRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_support_repo_impersonation_requires_reason_and_future_expiry() -> None:
    """Every impersonation row must have a valid reason and future expires_at."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            users = UserRepository(session)
            owner = await users.upsert_from_oauth(
                provider="google", subject="sup-u1", email="sup@ex.com", name="Sup"
            )
            org = await OrgRepository(session).create_org(
                name="Support Org", slug="sup-org", owner_user_id=owner.id
            )
            repo = SupportRepository(session)
            case = await repo.create_case(
                org_id=org.id, user_id=owner.id, subject="Task stalled"
            )

            with pytest.raises(AppError) as no_reason:
                await repo.start_impersonation(
                    case_id=case.id,
                    admin_id="staff-1",
                    user_id=owner.id,
                    reason="  ",
                    expires_at=utc_now() + timedelta(minutes=30),
                )
            assert no_reason.value.code == ErrorCode.VALIDATION_ERROR

            with pytest.raises(AppError) as no_exp:
                await repo.start_impersonation(
                    case_id=case.id,
                    admin_id="staff-1",
                    user_id=owner.id,
                    reason="TICKET-101 debug stalled run",
                    expires_at=None,
                )
            assert no_exp.value.code == ErrorCode.VALIDATION_ERROR

            with pytest.raises(AppError) as past_exp:
                await repo.start_impersonation(
                    case_id=case.id,
                    admin_id="staff-1",
                    user_id=owner.id,
                    reason="TICKET-101 debug stalled run",
                    expires_at=utc_now() - timedelta(minutes=5),
                )
            assert past_exp.value.code == ErrorCode.VALIDATION_ERROR

            imp = await repo.start_impersonation(
                case_id=case.id,
                admin_id="staff-1",
                user_id=owner.id,
                reason="TICKET-101 debug stalled run",
                expires_at=utc_now() + timedelta(minutes=30),
                consent=True,
            )
            assert imp.reason == "TICKET-101 debug stalled run"
            assert imp.expires_at is not None

            ended = await repo.end_impersonation(imp.id)
            assert ended.ended_at is not None
            await session.commit()
    finally:
        await close_engine(engine)
