"""Streaming Text-to-Speech (TTS) providers, router, and Thai text normalization."""

from __future__ import annotations

from packages.realtime.tts.azure_tts import AzureTtsProvider
from packages.realtime.tts.base import TtsConfig, TtsProvider, synthesize_tone_frames
from packages.realtime.tts.elevenlabs import ElevenLabsTtsProvider
from packages.realtime.tts.google_tts import GoogleTtsProvider
from packages.realtime.tts.local_thai_tts import LocalThaiTtsProvider
from packages.realtime.tts.openai_compat_tts import OpenAiCompatTtsProvider
from packages.realtime.tts.router import TtsProviderProfile, TtsRouter
from packages.realtime.tts.text_prep import int_to_thai_words, prepare_tts_text

__all__ = [
    "AzureTtsProvider",
    "ElevenLabsTtsProvider",
    "GoogleTtsProvider",
    "LocalThaiTtsProvider",
    "OpenAiCompatTtsProvider",
    "TtsConfig",
    "TtsProvider",
    "TtsProviderProfile",
    "TtsRouter",
    "int_to_thai_words",
    "prepare_tts_text",
    "synthesize_tone_frames",
]
