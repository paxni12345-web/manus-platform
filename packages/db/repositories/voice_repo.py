"""Repository for voice sessions, transcripts, calls, and render jobs."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import utc_now
from packages.db.models.call_record import CallRecordModel
from packages.db.models.render_job import RenderJobModel
from packages.db.models.transcript import TranscriptModel
from packages.db.models.voice_session import VoiceSessionModel
from packages.db.repositories.base import cursor_rowcount


class VoiceRepository:
    """Async CRUD and retention repository for realtime voice and render tables."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_session(
        self,
        *,
        task_id: str,
        user_id: str,
        channel: str = "web_webrtc",
        lang: str = "th",
        consent_json: dict[str, Any] | None = None,
    ) -> VoiceSessionModel:
        """Create and flush a new voice session."""
        row = VoiceSessionModel(
            task_id=task_id,
            user_id=user_id,
            channel=channel,
            lang=lang,
            started_at=utc_now(),
            consent_json=dict(consent_json or {}),
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def get_session(self, session_id: str) -> VoiceSessionModel | None:
        """Fetch a voice session by ID."""
        return await self._session.get(VoiceSessionModel, session_id)

    async def end_session(self, session_id: str) -> VoiceSessionModel | None:
        """Mark a voice session as ended at current UTC time."""
        row = await self.get_session(session_id)
        if row is None:
            return None
        row.ended_at = utc_now()
        await self._session.flush()
        return row

    async def add_transcript(
        self,
        *,
        session_id: str,
        speaker: str,
        text: str,
        confidence: float = 1.0,
        ts: datetime | None = None,
        retention_until: datetime | None = None,
    ) -> TranscriptModel:
        """Append a transcript utterance to a voice session."""
        row = TranscriptModel(
            session_id=session_id,
            speaker=speaker,
            ts=ts or utc_now(),
            text=text,
            confidence=confidence,
            retention_until=retention_until,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def list_transcripts(self, *, session_id: str) -> list[TranscriptModel]:
        """List transcripts for a session ordered chronologically."""
        stmt = (
            select(TranscriptModel)
            .where(TranscriptModel.session_id == session_id)
            .order_by(TranscriptModel.ts.asc(), TranscriptModel.id.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def delete_session_transcripts(self, *, session_id: str) -> int:
        """Delete all transcripts belonging to `session_id` and return deleted count."""
        stmt = delete(TranscriptModel).where(TranscriptModel.session_id == session_id)
        res = await self._session.execute(stmt)
        await self._session.flush()
        return cursor_rowcount(res)

    async def purge_expired_transcripts(self, *, before: datetime | None = None) -> int:
        """Delete transcripts whose `retention_until` is at or before `before`."""
        cutoff = before or utc_now()
        stmt = delete(TranscriptModel).where(
            TranscriptModel.retention_until.is_not(None),
            TranscriptModel.retention_until <= cutoff,
        )
        res = await self._session.execute(stmt)
        await self._session.flush()
        return cursor_rowcount(res)

    async def create_call(
        self,
        *,
        direction: str,
        from_ref: str,
        to_ref: str,
        user_id: str | None = None,
        state: str = "ringing",
        campaign_approved: bool = False,
    ) -> CallRecordModel:
        """Create a telephony call audit record."""
        row = CallRecordModel(
            user_id=user_id,
            direction=direction,
            from_ref=from_ref,
            to_ref=to_ref,
            state=state,
            campaign_approved=campaign_approved,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def get_call(self, call_id: str) -> CallRecordModel | None:
        """Fetch a call record by ID."""
        return await self._session.get(CallRecordModel, call_id)

    async def update_call_state(
        self,
        call_id: str,
        *,
        state: str,
        duration: int | None = None,
        recording_key: str | None = None,
    ) -> CallRecordModel | None:
        """Update call state, optional duration, and optional recording key."""
        row = await self.get_call(call_id)
        if row is None:
            return None
        row.state = state
        if duration is not None:
            row.duration = duration
        if recording_key is not None:
            row.recording_key = recording_key
        await self._session.flush()
        return row

    async def create_render_job(
        self,
        *,
        task_id: str,
        user_id: str,
        spec: dict[str, Any],
        cost: Decimal = Decimal("0.000000"),
    ) -> RenderJobModel:
        """Create a queued video render job."""
        row = RenderJobModel(
            task_id=task_id,
            user_id=user_id,
            spec=dict(spec),
            state="queued",
            cost=cost,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def get_render_job(self, job_id: str) -> RenderJobModel | None:
        """Fetch a render job by ID."""
        return await self._session.get(RenderJobModel, job_id)

    async def update_render_job(
        self,
        job_id: str,
        *,
        state: str,
        output_key: str | None = None,
        cost: Decimal | None = None,
    ) -> RenderJobModel | None:
        """Update render job execution state, output key, or cost."""
        row = await self.get_render_job(job_id)
        if row is None:
            return None
        row.state = state
        if output_key is not None:
            row.output_key = output_key
        if cost is not None:
            row.cost = cost
        await self._session.flush()
        return row


__all__ = ["VoiceRepository"]
