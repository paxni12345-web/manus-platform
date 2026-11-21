"""TtsProvider protocol and synthesized audio container.

Callers: tts_speak providers and tool.
Constraints: Keys remain server-side.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


class TtsProviderError(RuntimeError):
    """Normalized TTS provider failure."""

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
class SynthesizedAudio:
    """Raw synthesized audio bytes and mime type."""

    data: bytes
    mime: str = "audio/mpeg"


@runtime_checkable
class TtsProvider(Protocol):
    """Server-side Text-to-Speech provider protocol."""

    async def synthesize(
        self,
        text: str,
        *,
        voice: str | None = None,
        lang: str = "th",
    ) -> SynthesizedAudio:
        """Synthesize speech audio bytes for text."""
