"""Unit tests for `packages.db.repositories.skill_repo`."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.skill_repo import SkillRepository


@pytest.mark.asyncio
async def test_skill_repo_enforces_uniqueness_and_crud() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = SkillRepository(session)
            s1 = await repo.install(
                owner_type="user",
                owner_id="01JUSR00000000000000000001",
                name="pdf-summary",
                version="1.0.0",
                source="user",
                manifest={"name": "pdf-summary"},
                sha256="a" * 64,
            )
            assert s1.name == "pdf-summary"

            with pytest.raises(AppError) as exc_info:
                await repo.install(
                    owner_type="user",
                    owner_id="01JUSR00000000000000000001",
                    name="pdf-summary",
                    version="1.0.0",
                    source="user",
                    manifest={"name": "pdf-summary"},
                    sha256="a" * 64,
                )
            assert exc_info.value.code == ErrorCode.SKILL_POLICY_REJECTED

            assert (
                await repo.set_enabled(
                    owner_type="user",
                    owner_id="01JUSR00000000000000000001",
                    name="pdf-summary",
                    enabled=False,
                )
                is True
            )
            assert await repo.list_for_owner("user", "01JUSR00000000000000000001") == []
            assert (
                len(
                    await repo.list_for_owner(
                        "user", "01JUSR00000000000000000001", include_disabled=True
                    )
                )
                == 1
            )
            assert (
                await repo.uninstall(
                    owner_type="user",
                    owner_id="01JUSR00000000000000000001",
                    name="pdf-summary",
                )
                == 1
            )
            await session.commit()
    finally:
        await close_engine(engine)
