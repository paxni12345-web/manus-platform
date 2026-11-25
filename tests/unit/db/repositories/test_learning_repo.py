"""Unit tests for LearningRepository verifying lineage-based forgetting."""

from __future__ import annotations

from typing import cast

import pytest
from sqlalchemy import Table, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from packages.db.base import Base
from packages.db.models.learning_proposal import (
    LearningConsentModel,
    LearningLineageModel,
    LearningProposalModel,
)
from packages.db.repositories.learning_repo import LearningRepository


@pytest.mark.asyncio
async def test_learning_repo_flags_derived_proposals_when_task_deleted() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    tables: list[Table] = [
        cast(Table, LearningProposalModel.__table__),
        cast(Table, LearningLineageModel.__table__),
        cast(Table, LearningConsentModel.__table__),
    ]
    async with engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.create_all(c, tables=tables))

    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        repo = LearningRepository(session)
        p1 = await repo.create_proposal(
            owner="01USER_A000000000000000000",
            kind="skill",
            title="Report Skill",
            body_ref="skills/report",
            source_task_ids=["task_1", "task_2"],
        )
        p2 = await repo.create_proposal(
            owner="01USER_A000000000000000000",
            kind="lesson",
            title="Keep Lesson",
            body_ref="lessons/keep",
            source_task_ids=["task_3"],
        )

        affected = await repo.flag_task_deleted("task_1")
        assert affected == [p1.id]

        reloaded_p1 = await repo.get_proposal(p1.id, owner="01USER_A000000000000000000")
        reloaded_p2 = await repo.get_proposal(p2.id, owner="01USER_A000000000000000000")
        assert reloaded_p1 is not None and reloaded_p1.status == "forgotten"
        assert reloaded_p2 is not None and reloaded_p2.status == "pending"

        lineage = (
            await session.execute(
                select(LearningLineageModel).where(
                    LearningLineageModel.task_id == "task_1"
                )
            )
        ).scalar_one()
        assert lineage.flagged_for_forget is True

    await engine.dispose()
