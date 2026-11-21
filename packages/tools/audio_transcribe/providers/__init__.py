"""Server-side Speech-to-Text (STT) providers."""

from __future__ import annotations

from packages.tools.audio_transcribe.providers.base import (
    SttProvider,
    SttProviderError,
    TranscriptResult,
    TranscriptSegment,
)
from packages.tools.audio_transcribe.providers.gemini_stt import GeminiSttProvider
from packages.tools.audio_transcribe.providers.whisper_compat import (
    WhisperCompatProvider,
)

__all__ = [
    "GeminiSttProvider",
    "SttProvider",
    "SttProviderError",
    "TranscriptResult",
    "TranscriptSegment",
    "WhisperCompatProvider",
]
