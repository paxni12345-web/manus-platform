"""Server-side Text-to-Speech (TTS) providers."""

from __future__ import annotations

from packages.tools.tts_speak.providers.base import (
    SynthesizedAudio,
    TtsProvider,
    TtsProviderError,
)
from packages.tools.tts_speak.providers.fish_audio import FishAudioTtsProvider
from packages.tools.tts_speak.providers.gemini_tts import GeminiTtsProvider

__all__ = [
    "FishAudioTtsProvider",
    "GeminiTtsProvider",
    "SynthesizedAudio",
    "TtsProvider",
    "TtsProviderError",
]
