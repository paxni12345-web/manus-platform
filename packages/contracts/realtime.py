"""Ext2 realtime voice, telephony, meeting bot, and video render contracts.

Callers: packages/realtime, db voice_repo, API voice/telephony/render routers, worker.
Constraints: Contracts layer only (stdlib/pydantic/contracts.common); <= 300 LOC.
"""

from __future__ import annotations

from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.common import Money, UtcDateTime, new_ulid, utc_now


class RecordingConsentStatus(StrEnum):
    """Explicit consent states required before any audio/video recording."""

    denied = "denied"
    granted = "granted"
    revoked = "revoked"


class CallDirection(StrEnum):
    """Direction of a telephony call session."""

    inbound = "inbound"
    outbound = "outbound"


class CallState(StrEnum):
    """Finite-state lifecycle of a telephony call."""

    ringing = "ringing"
    answered = "answered"
    on_hold = "on_hold"
    transferred = "transferred"
    completed = "completed"
    failed = "failed"


class RenderJobState(StrEnum):
    """Execution states for asynchronous video render jobs."""

    queued = "queued"
    running = "running"
    completed = "completed"
    cancelled = "cancelled"
    failed = "failed"


class VoiceSessionSpec(BaseModel):
    """Configuration and explicit consent state for a duplex voice session."""

    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    task_id: str = Field(min_length=2, max_length=64)
    user_id: str = Field(min_length=2, max_length=64)
    channel: str = Field(default="web_webrtc", min_length=2, max_length=64)
    lang: str = Field(default="th", min_length=2, max_length=16)
    stt: str = Field(default="deepgram", min_length=2, max_length=64)
    tts: str = Field(default="google_tts", min_length=2, max_length=64)
    voice: str = Field(default="th-TH-Standard-A", min_length=2, max_length=128)
    consent: RecordingConsentStatus = RecordingConsentStatus.denied
    ai_disclosure_acknowledged: bool = False
    started_at: UtcDateTime = Field(default_factory=utc_now)


class TranscriptSegment(BaseModel):
    """Time-aligned transcript utterance produced by STT and diarization."""

    model_config = ConfigDict(extra="forbid")

    segment_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    session_id: str = Field(min_length=2, max_length=64)
    speaker: str = Field(default="user", min_length=1, max_length=64)
    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=0)
    text: str = Field(min_length=1, max_length=8000)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    lang: str = Field(default="th", max_length=16)
    created_at: UtcDateTime = Field(default_factory=utc_now)


class CallRecord(BaseModel):
    """Telephony call audit record with disclosure and consent metadata."""

    model_config = ConfigDict(extra="forbid")

    call_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    direction: CallDirection
    from_ref: str = Field(min_length=2, max_length=128)
    to_ref: str = Field(min_length=2, max_length=128)
    state: CallState = CallState.ringing
    duration_seconds: int = Field(default=0, ge=0)
    recording_key: str | None = Field(default=None, max_length=256)
    ai_announced: bool = True
    consent: RecordingConsentStatus = RecordingConsentStatus.denied
    created_at: UtcDateTime = Field(default_factory=utc_now)


class MeetingRecord(BaseModel):
    """Authorized meeting bot participation and structured summary metadata."""

    model_config = ConfigDict(extra="forbid")

    meeting_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    platform: str = Field(pattern=r"^(zoom|meet|teams)$")
    organizer_user_id: str = Field(min_length=2, max_length=64)
    announced_recording: bool = True
    participants: list[str] = Field(default_factory=list, max_length=200)
    summary_markdown: str = Field(default="", max_length=32_000)
    action_items: list[str] = Field(default_factory=list, max_length=100)


class RenderJob(BaseModel):
    """Asynchronous timeline video rendering job specification and cost."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(default_factory=new_ulid, min_length=4, max_length=64)
    task_id: str = Field(min_length=2, max_length=64)
    timeline_spec: dict[str, Any] = Field(default_factory=dict)
    state: RenderJobState = RenderJobState.queued
    output_key: str | None = Field(default=None, max_length=256)
    cost: Money = Field(default=Decimal("0.000000"), ge=Decimal("0"))
    ai_watermarked: bool = True
    created_at: UtcDateTime = Field(default_factory=utc_now)


__all__ = [
    "CallDirection",
    "CallRecord",
    "CallState",
    "MeetingRecord",
    "RecordingConsentStatus",
    "RenderJob",
    "RenderJobState",
    "TranscriptSegment",
    "VoiceSessionSpec",
]
