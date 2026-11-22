"""Unit tests for `apps.api.services.privacy_service`."""

from __future__ import annotations

import pytest

from apps.api.services.privacy_service import PrivacyService
from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.platform.retention.legal_hold import LegalHoldRegistry


@pytest.mark.asyncio
async def test_privacy_service_export_and_deletion_guards() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        holds = LegalHoldRegistry()
        svc = PrivacyService(legal_holds=holds)
        uid = new_ulid()
        async with factory() as session:
            exp_job = await svc.request_export(session=session, user_id=uid)
            assert exp_job.kind == "export"

            with pytest.raises(AppError) as exc_info:
                await svc.request_deletion(
                    session=session, user_id=uid, confirmed=False
                )
            assert exc_info.value.code == ErrorCode.VALIDATION_ERROR

            holds.place_hold(uid, reason="legal")
            with pytest.raises(AppError) as exc_hold:
                await svc.request_deletion(session=session, user_id=uid, confirmed=True)
            assert exc_hold.value.code == ErrorCode.AUTH_FORBIDDEN
            await session.commit()
    finally:
        await close_engine(engine)
