"""Unit tests for `packages.db.repositories.api_key_repo`.

Callers: Pytest B03 unit test suite.
Constraints: Validates raw prefix rejection, hash length checks, lookup, and revoke.
"""

from __future__ import annotations

import hashlib

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.api_key_repo import ApiKeyRepository
from packages.db.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_api_key_repo_rejects_raw_keys_and_supports_revocation() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            user = await UserRepository(session).upsert_from_oauth(
                provider="github",
                subject="ak-sub",
                email="apikey@example.com",
                name="Key Holder",
            )
            repo = ApiKeyRepository(session)
            digest = hashlib.sha256(b"secret-token-material").hexdigest()

            for raw_secret in (
                "sk_live_0123456789abcdef0123456789abcdef",
                "mk_test_0123456789abcdef0123456789abcdef",
            ):
                with pytest.raises(AppError) as err:
                    await repo.create(
                        user_id=user.id, prefix="mp_abcd1234", key_hash=raw_secret
                    )
                assert err.value.code == ErrorCode.VALIDATION_ERROR

            with pytest.raises(AppError) as short_err:
                await repo.create(
                    user_id=user.id, prefix="mp_abcd1234", key_hash="too-short"
                )
            assert short_err.value.code == ErrorCode.VALIDATION_ERROR

            created = await repo.create(
                user_id=user.id,
                prefix="mp_abcd1234",
                key_hash=digest,
                name="CI runner",
                scopes=("tasks:read", "tasks:write"),
            )
            await session.commit()

            found = await repo.find_by_prefix("mp_abcd1234")
            assert found is not None and found.id == created.id
            assert await repo.touch(created.id) is True

            assert len(await repo.list_by_user(user.id)) == 1
            assert await repo.revoke(created.id, user_id=user.id) is True
            assert await repo.find_by_prefix("mp_abcd1234") is None
            assert (
                await repo.find_by_prefix("mp_abcd1234", include_revoked=True)
                is not None
            )
            assert await repo.list_by_user(user.id) == []
            assert len(await repo.list_by_user(user.id, include_revoked=True)) == 1
            await session.commit()
    finally:
        await close_engine(engine)
