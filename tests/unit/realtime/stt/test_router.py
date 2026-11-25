"""Unit tests for SttRouter failover without dropping audio."""

from __future__ import annotations

import math
from collections.abc import AsyncIterator

from packages.realtime.audio.frames import AudioFrame, samples_to_pcm16
from packages.realtime.stt.base import SttConfig, SttEvent
from packages.realtime.stt.router import ProviderProfile, SttRouter


class _FailingProvider:
    name = "failing_stt"
    should_fail: bool = True

    def supports_lang(self, lang: str) -> bool:
        return True

    async def stream(
        self, frames: AsyncIterator[AudioFrame], config: SttConfig | None = None
    ) -> AsyncIterator[SttEvent]:
        if self.should_fail:
            raise RuntimeError("upstream 503")
        yield SttEvent(
            is_final=True, text="", confidence=0.0, lang="th", provider=self.name
        )


class _BackupProvider:
    name = "backup_stt"

    def supports_lang(self, lang: str) -> bool:
        return True

    async def stream(
        self, frames: AsyncIterator[AudioFrame], config: SttConfig | None = None
    ) -> AsyncIterator[SttEvent]:
        count = 0
        async for _ in frames:
            count += 1
        yield SttEvent(
            is_final=True,
            text=f"frames={count}",
            confidence=0.99,
            lang=(config or SttConfig()).lang,
            provider=self.name,
        )


async def _two_frames() -> AsyncIterator[AudioFrame]:
    pcm = samples_to_pcm16([int(5000 * math.sin(i)) for i in range(160)])
    yield AudioFrame(pcm=pcm, sample_rate=16000, ts_ms=0)
    yield AudioFrame(pcm=pcm, sample_rate=16000, ts_ms=10)


async def test_stt_router_fails_over_without_dropping_frames() -> None:
    router = SttRouter(
        [
            ProviderProfile(
                provider=_FailingProvider(), cost_per_min=0.01, latency_ms=50
            ),
            ProviderProfile(
                provider=_BackupProvider(), cost_per_min=0.02, latency_ms=100
            ),
        ]
    )
    events = [ev async for ev in router.stream(_two_frames(), SttConfig(lang="th"))]
    assert len(events) == 1
    assert events[0].provider == "backup_stt"
    assert events[0].text == "frames=2"
