"""Unit tests for ConsentSweeper: purges revoked consent items within SLA."""

from __future__ import annotations

from datetime import timedelta

import pytest

from apps.worker.consent_sweeper import ConsentRevocationItem, ConsentSweeper
from packages.contracts.common import utc_now
from packages.contracts.mlops import ConsentScope
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.models.dataset import DatasetMemberModel, DatasetModel  # noqa: F401
from packages.db.models.trajectory_index import TrajectoryIndexModel  # noqa: F401
from packages.db.repositories.mlops_repo import MLOpsRepository


@pytest.mark.asyncio
async def test_consent_sweeper_removes_revoked_items_within_sla() -> None:
    """Revoked trajectories are soft-deleted and removed from datasets within SLA."""
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = MLOpsRepository(session)
            t1 = await repo.create_trajectory(
                task_id="task-c1",
                owner_hash="owner_revoked_0000000001",
                region="ap-southeast-1",
                consent_scope=ConsentScope.training_redacted,
                storage_key="s3://mlops/c1.json",
            )
            t2 = await repo.create_trajectory(
                task_id="task-c2",
                owner_hash="owner_active_00000000002",
                region="ap-southeast-1",
                consent_scope=ConsentScope.training_redacted,
                storage_key="s3://mlops/c2.json",
            )
            ds = await repo.create_dataset(
                name="consent-ds",
                version="v1",
                recipe={},
                card_key="s3://cards/consent.md",
                created_by="res-1",
                trajectory_ids=[t1.id, t2.id],
            )

            now = utc_now()
            sweeper = ConsentSweeper(repo)
            result = await sweeper.sweep(
                [
                    ConsentRevocationItem(
                        owner_hash="owner_revoked_0000000001",
                        revoked_at=now - timedelta(seconds=60),
                        sla_seconds=300,
                    )
                ],
                now=now,
            )
            assert result.revoked_trajectories == 1
            assert result.sla_breaches == []

            refreshed_ds = await repo.get_dataset(ds.id)
            assert refreshed_ds is not None
            assert refreshed_ds.row_count == 1
            assert [
                m.trajectory_id for m in await repo.list_dataset_members(ds.id)
            ] == [t2.id]
            await session.commit()
    finally:
        await close_engine(engine)
