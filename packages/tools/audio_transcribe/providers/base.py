"""SttProvider protocol and transcript segment dataclasses.

Callers: audio_transcribe providers, chunker, and tool.
Constraints: Keys remain server-side.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


class SttProviderError(RuntimeError):
    """Normalized STT provider error with HTTP status and retryability."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable


@dataclass(frozen=True, slots=True)
class TranscriptSegment:
    """Timestamped transcript segment with optional speaker label."""

    start_s: float
    end_s: float
    text: str
    speaker: str | None = None


@dataclass(slots=True)
class TranscriptResult:
    """Full transcript returned by an STT provider."""

    text: str
    segments: list[TranscriptSegment] = field(default_factory=list)
    language: str | None = None


@runtime_checkable
class SttProvider(Protocol):
    """Server-side Speech-to-Text provider protocol."""

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        mime: str = "audio/wav",
        lang: str | None = None,
        diarize: bool = False,
    ) -> TranscriptResult:
        """Transcribe audio_bytes into text and timestamped segments."""
