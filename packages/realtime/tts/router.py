"""TTS router with voice/provider selection and frequent-phrase audio caching."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import AsyncIterator
from dataclasses import dataclass

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.tts.base import TtsConfig, TtsProvider


@dataclass(frozen=True, slots=True)
class TtsProviderProfile:
    """Routing profile for a TTS provider."""

    provider: TtsProvider
    cost_per_1k_chars: float
    latency_ms: int
    priority: int = 0


class TtsRouter:
    """Routes TTS requests by language/cost/latency and caches frequent phrases."""

    def __init__(
        self,
        profiles: list[TtsProviderProfile],
        cache_capacity: int = 128,
    ) -> None:
        if not profiles:
            raise ValueError("TtsRouter requires at least one TtsProviderProfile")
        self._profiles = list(profiles)
        self._cache_capacity = max(1, cache_capacity)
        self._cache: OrderedDict[tuple[str, str, str, str], list[AudioFrame]] = (
            OrderedDict()
        )
        self.cache_hits: int = 0
        self.cache_misses: int = 0

    def select_provider(self, lang: str) -> TtsProvider:
        """Select highest-priority language-compatible TTS provider."""
        eligible = [p for p in self._profiles if p.provider.supports_lang(lang)]
        if not eligible:
            raise ValueError(f"No TTS provider supports language: {lang}")
        eligible.sort(key=lambda p: (p.priority, p.latency_ms, p.cost_per_1k_chars))
        return eligible[0].provider

    async def synth_stream(
        self,
        text: str,
        voice: str | None = None,
        style: str = "neutral",
        config: TtsConfig | None = None,
    ) -> AsyncIterator[AudioFrame]:
        """Synthesize text, serving cached frames on repeated phrases."""
        cfg = config or TtsConfig()
        resolved_voice = voice or cfg.voice
        provider = self.select_provider(cfg.lang)
        cache_key = (provider.name, resolved_voice, style, text)

        if cache_key in self._cache:
            self.cache_hits += 1
            self._cache.move_to_end(cache_key)
            for frame in self._cache[cache_key]:
                yield frame
            return

        self.cache_misses += 1
        collected: list[AudioFrame] = []
        async for frame in provider.synth_stream(
            text, voice=resolved_voice, style=style, config=cfg
        ):
            collected.append(frame)
            yield frame

        self._cache[cache_key] = collected
        if len(self._cache) > self._cache_capacity:
            self._cache.popitem(last=False)
