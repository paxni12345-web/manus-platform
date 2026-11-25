"""Streaming Speech-to-Text (STT) providers, routing, and custom lexicons."""

from __future__ import annotations

from packages.realtime.stt.azure_stt import AzureSttProvider
from packages.realtime.stt.base import SttConfig, SttEvent, SttProvider, WordTiming
from packages.realtime.stt.deepgram_stream import DeepgramSttProvider
from packages.realtime.stt.google_stt import GoogleSttProvider
from packages.realtime.stt.lexicon import CustomLexiconStore, LexiconEntry
from packages.realtime.stt.router import ProviderProfile, SttRouter
from packages.realtime.stt.whisper_local import WhisperLocalSttProvider

__all__ = [
    "AzureSttProvider",
    "CustomLexiconStore",
    "DeepgramSttProvider",
    "GoogleSttProvider",
    "LexiconEntry",
    "ProviderProfile",
    "SttConfig",
    "SttEvent",
    "SttProvider",
    "SttRouter",
    "WhisperLocalSttProvider",
    "WordTiming",
]
