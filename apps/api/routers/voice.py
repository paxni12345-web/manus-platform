"""FastAPI router for duplex voice sessions, WebRTC tokens, and transcripts.

Callers: apps.api.app_factory, Web/Mobile voice clients, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox; <= 300 LOC.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.realtime import RecordingConsentStatus

router = APIRouter(prefix="/v1/voice", tags=["voice"])


class CreateVoiceSessionIn(BaseModel):
    """Payload to start a duplex voice session and mint a WebRTC token."""

    task_id: str = Field(min_length=2, max_length=64)
    channel: str = Field(default="web_webrtc", min_length=2, max_length=64)
    lang: str = Field(default="th", min_length=2, max_length=16)
    consent: RecordingConsentStatus = RecordingConsentStatus.denied
    record_audio: bool = False
    ai_disclosure_acknowledged: bool = False


class StartRecordingIn(BaseModel):
    """Payload to explicitly start recording an active voice session."""

    consent: RecordingConsentStatus


class AddTranscriptIn(BaseModel):
    """Payload to append a transcript segment to a voice session."""

    speaker: str = Field(default="user", min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=8000)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


@dataclass(slots=True)
class VoiceStore:
    """In-memory store backing voice sessions and transcripts when no DB is bound."""

    sessions: dict[str, dict[str, Any]] = field(default_factory=dict)
    transcripts: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    token_secret: str = field(default_factory=lambda: secrets.token_hex(16))


def _get_store(request: Request) -> VoiceStore:
    store = _state_attr(request, "voice_store")
    if isinstance(store, VoiceStore):
        return store
    created = VoiceStore()
    if getattr(request, "app", None) is not None:
        request.app.state.voice_store = created
    return created


def _mint_webrtc_token(
    *, session_id: str, user_id: str, secret: str
) -> tuple[str, int]:
    expires_at = int(time.time()) + 3600
    payload = f"{session_id}:{user_id}:{expires_at}".encode()
    sig = hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return f"rtc.{session_id}.{expires_at}.{sig[:24]}", expires_at


def _require_owned_session(
    store: VoiceStore, session_id: str, user_id: str
) -> dict[str, Any]:
    session = store.sessions.get(session_id)
    if session is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Voice session not found.")
    if session.get("user_id") != user_id:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Forbidden: voice session belongs to another user.",
        )
    return session


@router.post("/sessions")
def create_voice_session(
    body: CreateVoiceSessionIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[VoiceStore, Depends(_get_store)],
) -> dict[str, Any]:
    """Create a voice session and issue a scoped WebRTC token."""
    if body.record_audio and body.consent != RecordingConsentStatus.granted:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Explicit recording consent is required before recording audio.",
        )

    session_id = new_ulid()
    token, expires_at = _mint_webrtc_token(
        session_id=session_id,
        user_id=user.id,
        secret=store.token_secret,
    )
    record: dict[str, Any] = {
        "session_id": session_id,
        "task_id": body.task_id,
        "user_id": user.id,
        "channel": body.channel,
        "lang": body.lang,
        "consent": body.consent.value,
        "recording_active": body.record_audio,
        "ai_disclosure_acknowledged": body.ai_disclosure_acknowledged,
        "started_at": utc_now().isoformat(),
    }
    store.sessions[session_id] = record
    store.transcripts[session_id] = []
    return {
        **record,
        "webrtc_token": token,
        "expires_at": expires_at,
    }


@router.post("/sessions/{session_id}/recording")
def start_recording(
    session_id: str,
    body: StartRecordingIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[VoiceStore, Depends(_get_store)],
) -> dict[str, Any]:
    """Start audio recording for an owned session only when consent is granted."""
    session = _require_owned_session(store, session_id, user.id)
    if body.consent != RecordingConsentStatus.granted:
        session["consent"] = body.consent.value
        session["recording_active"] = False
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Cannot start recording without granted consent.",
        )
    session["consent"] = RecordingConsentStatus.granted.value
    session["recording_active"] = True
    return {
        "session_id": session_id,
        "consent": session["consent"],
        "recording_active": True,
    }


@router.post("/sessions/{session_id}/transcripts")
def append_transcript(
    session_id: str,
    body: AddTranscriptIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[VoiceStore, Depends(_get_store)],
) -> dict[str, Any]:
    """Append a transcript segment to an owned voice session."""
    _require_owned_session(store, session_id, user.id)
    item = {
        "id": new_ulid(),
        "session_id": session_id,
        "speaker": body.speaker,
        "text": body.text,
        "confidence": body.confidence,
        "ts": utc_now().isoformat(),
    }
    store.transcripts.setdefault(session_id, []).append(item)
    return item


@router.get("/sessions/{session_id}/transcripts")
def get_transcripts(
    session_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[VoiceStore, Depends(_get_store)],
) -> dict[str, Any]:
    """List transcript utterances for an owned voice session."""
    _require_owned_session(store, session_id, user.id)
    return {
        "session_id": session_id,
        "transcripts": list(store.transcripts.get(session_id, [])),
    }


@router.delete("/sessions/{session_id}/transcripts")
def delete_transcripts(
    session_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    store: Annotated[VoiceStore, Depends(_get_store)],
) -> dict[str, Any]:
    """Delete all transcripts for an owned voice session."""
    _require_owned_session(store, session_id, user.id)
    existing = store.transcripts.get(session_id, [])
    count = len(existing)
    store.transcripts[session_id] = []
    return {"session_id": session_id, "deleted": count}


__all__ = [
    "AddTranscriptIn",
    "CreateVoiceSessionIn",
    "StartRecordingIn",
    "VoiceStore",
    "router",
]
