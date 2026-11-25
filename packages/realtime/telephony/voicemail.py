"""Voicemail capture, transcription, and summary generation."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

from packages.contracts.common import new_ulid


@dataclass(frozen=True, slots=True)
class VoicemailMessage:
    """Stored voicemail with optional transcript and summary."""

    voicemail_id: str
    call_id: str
    caller_ref: str
    transcript: str
    summary: str
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class VoicemailBox:
    """Stores voicemails and produces concise summaries."""

    def __init__(
        self,
        transcribe_fn: Callable[[bytes], str] | None = None,
    ) -> None:
        self._transcribe_fn = transcribe_fn
        self._messages: list[VoicemailMessage] = []

    def deposit(
        self, call_id: str, caller_ref: str, audio_pcm: bytes, transcript: str = ""
    ) -> VoicemailMessage:
        """Store a voicemail, transcribing audio_pcm if transcript is not supplied."""
        resolved_text = transcript.strip()
        if not resolved_text and self._transcribe_fn is not None:
            resolved_text = self._transcribe_fn(audio_pcm).strip()
        if not resolved_text:
            resolved_text = "(no speech detected)"
        summary = (
            resolved_text[:120] + "..." if len(resolved_text) > 120 else resolved_text
        )
        msg = VoicemailMessage(
            voicemail_id=new_ulid(),
            call_id=call_id,
            caller_ref=caller_ref,
            transcript=resolved_text,
            summary=summary,
        )
        self._messages.append(msg)
        return msg

    def list_messages(self) -> list[VoicemailMessage]:
        """Return all stored voicemails."""
        return list(self._messages)
