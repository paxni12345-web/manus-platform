"""Unit tests for `packages.db.repositories.connector_repo`."""

from __future__ import annotations

import pytest

from packages.contracts.connector import ConnectorStatus
from packages.db.engine import close_engine, create_db_engine, create_session_factory
from packages.db.models import Base
from packages.db.repositories.connector_repo import ConnectorRepository


@pytest.mark.asyncio
async def test_connector_repo_lifecycle_and_no_plaintext_token() -> None:
    engine = create_db_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)

    try:
        async with factory() as session:
            repo = ConnectorRepository(session)
            acc = await repo.create_account(
                owner_type="user",
                owner_id="01JUSR00000000000000000001",
                connector_id="gmail",
                scopes=["gmail.send", "gmail.readonly"],
                token_ref="vault://ref-1",
            )
            assert acc.status == ConnectorStatus.active.value
            assert acc.scopes == ["gmail.readonly", "gmail.send"]
            assert not hasattr(acc, "access_token")
            assert not hasattr(acc, "plaintext_token")

            await repo.upsert_token(
                account_id=acc.id,
                ciphertext=b"enc-bytes-v1",
                key_id="kms-key-1",
                nonce=b"nonce-123456",
                token_ref="vault://ref-1",
            )
            tok = await repo.get_token(acc.id)
            assert tok is not None
            assert tok.ciphertext == b"enc-bytes-v1"

            active = await repo.find_active(
                "user", "01JUSR00000000000000000001", "gmail"
            )
            assert active is not None and active.id == acc.id

            rotated = await repo.rotate_token_ref(
                account_id=acc.id,
                new_token_ref="vault://ref-2",
                ciphertext=b"enc-bytes-v2",
                key_id="kms-key-2",
                nonce=b"nonce-654321",
            )
            assert rotated is True
            tok2 = await repo.get_token(acc.id)
            assert tok2 is not None and tok2.key_id == "kms-key-2"

            assert await repo.mark_expired(acc.id) is True
            assert (
                await repo.find_active("user", "01JUSR00000000000000000001", "gmail")
                is None
            )
            await session.commit()
    finally:
        await close_engine(engine)
