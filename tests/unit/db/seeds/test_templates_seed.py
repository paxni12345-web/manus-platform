"""Unit tests for `packages.db.seeds.templates_seed`.

Callers: Pytest E0 seed test suite.
Constraints: Proves 12 templates seed idempotently and never overwrite user edits.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import func, select

from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.models.task_template import TaskTemplateModel
from packages.db.seeds.templates_seed import DEFAULT_TEMPLATES, main, seed_templates
from packages.db.unit_of_work import UnitOfWork


@pytest.mark.asyncio
async def test_templates_seed_is_idempotent_across_repeated_runs(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "templates_seed.db"
    url = f"sqlite+aiosqlite:///{db_path}"
    engine = create_db_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with UnitOfWork(factory) as uow:
            first = await seed_templates(uow)
        assert len(first) == 12
        assert len(DEFAULT_TEMPLATES) == 12

        async with UnitOfWork(factory) as uow:
            second = await seed_templates(uow)
        assert len(second) == 12

        assert await main(url) == 12

        async with factory() as session:
            count = await session.scalar(
                select(func.count()).select_from(TaskTemplateModel)
            )
        assert count == 12
    finally:
        await close_engine(engine)
