"""Unit tests for `packages.db.repositories.user_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Tests idempotent OAuth upserts, email normalization, locale updates.
"""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_user_repo_idempotent_oauth_upsert_and_conflict() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = UserRepository(session)
            first = await repo.upsert_from_oauth(
                provider="Google",
                subject="sub-123",
                email="Alice@Example.COM ",
                name="Alice",
            )
            second = await repo.upsert_from_oauth(
                provider="google",
                subject="sub-123",
                email="alice@example.com",
                name="Alice Updated",
            )
            assert first.id == second.id
            assert second.name == "Alice Updated"
            assert (await repo.get_by_email("ALICE@example.com")) is not None

            with pytest.raises(AppError) as conflict:
                await repo.upsert_from_oauth(
                    provider="github",
                    subject="gh-999",
                    email="alice@example.com",
                    name="Impostor",
                )
            assert conflict.value.code == ErrorCode.AUTH_FORBIDDEN

            updated = await repo.update_locale(first.id, "en")
            assert updated is not None and updated.locale == "en"
            await session.commit()
    finally:
        await close_engine(engine)
