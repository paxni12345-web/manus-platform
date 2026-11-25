"""Unit tests for VoiceRepository verifying CRUD and retention deletion."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import cast

import pytest
from sqlalchemy import Table
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from packages.contracts.common import utc_now
from packages.db.base import Base
from packages.db.models.call_record import CallRecordModel
from packages.db.models.render_job import RenderJobModel
from packages.db.models.transcript import TranscriptModel
from packages.db.models.voice_session import VoiceSessionModel
from packages.db.repositories.voice_repo import VoiceRepository


@pytest.mark.asyncio
async def test_voice_repo_crud_and_retention_deletion() -> None:
    """Deleting transcripts by session or retention removes all matching rows."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    tables: list[Table] = [
        cast(Table, VoiceSessionModel.__table__),
        cast(Table, TranscriptModel.__table__),
        cast(Table, CallRecordModel.__table__),
        cast(Table, RenderJobModel.__table__),
    ]
    async with engine.begin() as conn:
        await conn.run_sync(lambda c: Base.metadata.create_all(c, tables=tables))

    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with factory() as session:
        repo = VoiceRepository(session)
        now = utc_now()

        vs1 = await repo.create_session(
            task_id="01TASK_0000000000000000001",
            user_id="01USER_0000000000000000001",
            consent_json={"consent": "granted"},
        )
        vs2 = await repo.create_session(
            task_id="01TASK_0000000000000000002",
            user_id="01USER_0000000000000000001",
        )

        await repo.add_transcript(
            session_id=vs1.id,
            speaker="user",
            text="expired utterance",
            retention_until=now - timedelta(days=1),
        )
        await repo.add_transcript(
            session_id=vs1.id,
            speaker="agent",
            text="active utterance",
            retention_until=now + timedelta(days=7),
        )
        await repo.add_transcript(
            session_id=vs2.id,
            speaker="user",
            text="session 2 utterance",
        )

        purged = await repo.purge_expired_transcripts(before=now)
        assert purged == 1
        remaining_vs1 = await repo.list_transcripts(session_id=vs1.id)
        assert [t.text for t in remaining_vs1] == ["active utterance"]

        deleted = await repo.delete_session_transcripts(session_id=vs1.id)
        assert deleted == 1
        assert await repo.list_transcripts(session_id=vs1.id) == []
        assert len(await repo.list_transcripts(session_id=vs2.id)) == 1

        ended = await repo.end_session(vs1.id)
        assert ended is not None and ended.ended_at is not None

        call = await repo.create_call(
            direction="inbound",
            from_ref="+66810000001",
            to_ref="+6620000001",
            user_id="01USER_0000000000000000001",
        )
        updated_call = await repo.update_call_state(
            call.id, state="completed", duration=42, recording_key="rec/c1.ogg"
        )
        assert updated_call is not None
        assert updated_call.state == "completed"
        assert updated_call.duration == 42

        job = await repo.create_render_job(
            task_id="01TASK_0000000000000000001",
            user_id="01USER_0000000000000000001",
            spec={"clips": []},
            cost=Decimal("1.500000"),
        )
        updated_job = await repo.update_render_job(
            job.id, state="completed", output_key="renders/j1.mp4"
        )
        assert updated_job is not None
        assert updated_job.output_key == "renders/j1.mp4"

    await engine.dispose()
