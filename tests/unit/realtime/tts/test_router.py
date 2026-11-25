"""Unit tests for TtsRouter caching."""

from __future__ import annotations

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.tts.base import TtsConfig
from packages.realtime.tts.google_tts import GoogleTtsProvider
from packages.realtime.tts.router import TtsProviderProfile, TtsRouter


async def test_tts_router_caches_repeated_phrases() -> None:
    calls = 0

    def counting_synth(
        text: str, voice: str, style: str, cfg: TtsConfig
    ) -> list[AudioFrame]:
        nonlocal calls
        calls += 1
        from packages.realtime.tts.base import synthesize_tone_frames

        return synthesize_tone_frames(text, sample_rate=cfg.sample_rate)

    router = TtsRouter(
        [
            TtsProviderProfile(
                provider=GoogleTtsProvider(synth_fn=counting_synth),
                cost_per_1k_chars=0.016,
                latency_ms=120,
            )
        ]
    )

    first = [f async for f in router.synth_stream("สวัสดีครับ", voice="th-TH-Standard-A")]
    second = [f async for f in router.synth_stream("สวัสดีครับ", voice="th-TH-Standard-A")]

    assert len(first) == len(second)
    assert calls == 1
    assert router.cache_misses == 1
    assert router.cache_hits == 1
