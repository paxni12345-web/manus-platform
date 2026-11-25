"""Base STT streaming contract and event models."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from packages.realtime.audio.frames import AudioFrame


@dataclass(frozen=True, slots=True)
class WordTiming:
    """Word-level timestamp and confidence from an STT provider."""

    word: str
    start_ms: int
    end_ms: int
    confidence: float = 1.0


@dataclass(frozen=True, slots=True)
class SttEvent:
    """Partial or final transcription event emitted by an STT stream."""

    is_final: bool
    text: str
    confidence: float
    lang: str
    words: list[WordTiming] = field(default_factory=list)
    start_ms: int = 0
    end_ms: int = 0
    provider: str = ""


@dataclass(frozen=True, slots=True)
class SttConfig:
    """Configuration for an STT streaming session."""

    lang: str = "th"
    sample_rate: int = 16000
    interim_results: bool = True
    lexicon_terms: tuple[str, ...] = ()


@runtime_checkable
class SttProvider(Protocol):
    """Protocol implemented by all streaming STT providers."""

    name: str

    def supports_lang(self, lang: str) -> bool:
        """Return True if this provider supports the given BCP-47 language code."""
        ...

    def stream(
        self,
        frames: AsyncIterator[AudioFrame],
        config: SttConfig | None = None,
    ) -> AsyncIterator[SttEvent]:
        """Stream audio frames and yield partial/final SttEvent items."""
        ...
