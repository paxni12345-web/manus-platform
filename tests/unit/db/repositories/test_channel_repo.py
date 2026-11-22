"""Unit tests for ChannelRepository verifying owner isolation and hashed IDs."""

from __future__ import annotations

from typing import cast

import pytest
from sqlalchemy import Table
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from packages.channels.privacy import hash_external_id
from packages.contracts.channels import ChannelKind
from packages.db.base import Base
from packages.db.models.channel_config import ChannelConfigModel
from packages.db.models.channel_message_log import ChannelMessageLogModel
from packages.db.models.external_identity import ExternalIdentityModel
from packages.db.models.user import UserModel
from packages.db.repositories.channel_repo import ChannelRepository


@pytest.mark.asyncio
async def test_channel_repo_owner_isolation_and_hashed_identity() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    tables: list[Table] = [
        cast(Table, UserModel.__table__),
        cast(Table, ChannelConfigModel.__table__),
        cast(Table, ExternalIdentityModel.__table__),
        cast(Table, ChannelMessageLogModel.__table__),
    ]
    async with engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.create_all(c, tables=tables))

    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        session.add(
            UserModel(id="01USER_A000000000000000000", email="a@test", name="A")
        )
        session.add(
            UserModel(id="01USER_B000000000000000000", email="b@test", name="B")
        )
        await session.flush()

        repo = ChannelRepository(session)
        await repo.upsert_config(
            owner="01USER_A000000000000000000",
            channel="line_oa",
            enabled=True,
            credentials_ref="vault://channels/line_oa/a",
        )
        await repo.upsert_config(
            owner="01USER_B000000000000000000",
            channel="telegram",
            enabled=True,
            credentials_ref="vault://channels/telegram/b",
        )

        a_cfgs = await repo.list_configs(owner="01USER_A000000000000000000")
        assert len(a_cfgs) == 1
        assert a_cfgs[0].channel == "line_oa"

        ext_hash = hash_external_id(ChannelKind.line_oa, "U_raw_id_1")
        ident = await repo.link_identity(
            channel="line_oa",
            external_id_hash=ext_hash,
            user_id="01USER_A000000000000000000",
        )
        assert ident.external_id_hash == ext_hash
        assert "U_raw_id_1" not in ident.external_id_hash

        log = await repo.append_log(
            channel="line_oa",
            direction="inbound",
            event_id="evt_1",
            status="accepted",
        )
        assert log.event_id == "evt_1"

    await engine.dispose()
