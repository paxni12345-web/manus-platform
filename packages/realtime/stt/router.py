"""STT provider router selecting by language, cost, latency, with lossless fallback."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.stt.base import SttConfig, SttEvent, SttProvider


@dataclass(frozen=True, slots=True)
class ProviderProfile:
    """Routing metadata for an STT provider."""

    provider: SttProvider
    cost_per_min: float
    latency_ms: int
    priority: int = 0


async def _iter_frames(frames: list[AudioFrame]) -> AsyncIterator[AudioFrame]:
    for frame in frames:
        yield frame


class SttRouter:
    """Selects optimal STT provider and falls back without dropping audio frames."""

    def __init__(self, profiles: list[ProviderProfile]) -> None:
        if not profiles:
            raise ValueError("SttRouter requires at least one ProviderProfile")
        self._profiles = list(profiles)

    def rank_providers(
        self,
        lang: str,
        optimize_for: str = "latency",
    ) -> list[ProviderProfile]:
        """Rank language-compatible providers by latency, cost, or priority."""
        eligible = [p for p in self._profiles if p.provider.supports_lang(lang)]
        if optimize_for == "cost":
            return sorted(
                eligible, key=lambda p: (p.cost_per_min, p.latency_ms, p.priority)
            )
        return sorted(
            eligible, key=lambda p: (p.latency_ms, p.cost_per_min, p.priority)
        )

    async def stream(
        self,
        frames: AsyncIterator[AudioFrame],
        config: SttConfig | None = None,
        optimize_for: str = "latency",
    ) -> AsyncIterator[SttEvent]:
        """Stream frames through ranked providers, failing over cleanly on errors."""
        cfg = config or SttConfig()
        ranked = self.rank_providers(cfg.lang, optimize_for=optimize_for)
        if not ranked:
            raise ValueError(f"No STT provider supports language: {cfg.lang}")

        buffered: list[AudioFrame] = [f async for f in frames]
        last_error: Exception | None = None
        for profile in ranked:
            try:
                async for event in profile.provider.stream(_iter_frames(buffered), cfg):
                    yield event
                return
            except Exception as exc:
                last_error = exc
                continue
        if last_error is not None:
            raise last_error
