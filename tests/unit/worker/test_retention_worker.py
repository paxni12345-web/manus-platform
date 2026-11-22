"""Unit tests for `apps.worker.retention_worker`."""

from __future__ import annotations

import pytest

from apps.worker.retention_worker import RetentionWorker
from packages.contracts.common import new_ulid
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.retention_repo import RetentionRepository
from packages.platform.retention.legal_hold import LegalHoldRegistry
from packages.platform.retention.pdpa import PdpaService


@pytest.mark.asyncio
async def test_retention_worker_executes_delete_job() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        uid = new_ulid()
        async with factory() as session:
            job = await RetentionRepository(session).create_job(
                kind="delete", owner_type="user", owner_id=uid
            )
            await session.commit()

        async def _del(u: str) -> int:
            return 2

        pdpa = PdpaService(
            legal_holds=LegalHoldRegistry(),
            signing_secret="s",
            delete_db_user_data=_del,
            delete_storage_objects=_del,
            delete_embeddings=_del,
            anonymize_audit_records=_del,
        )
        worker = RetentionWorker(pdpa)
        async with factory() as session:
            status = await worker.process_job(session=session, job_id=job.id)
            await session.commit()
            assert status == "completed"
            updated = await RetentionRepository(session).get(job.id)
            assert updated is not None and updated.status == "completed"
    finally:
        await close_engine(engine)
