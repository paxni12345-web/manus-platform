"""Unit tests for DeepgramSttProvider reconnect deduplication."""

from __future__ import annotations

from collections.abc import AsyncIterator

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.stt.base import SttConfig, SttEvent
from packages.realtime.stt.deepgram_stream import (
    DeepgramStreamOptions,
    DeepgramSttProvider,
)


async def _dummy_frames() -> AsyncIterator[AudioFrame]:
    yield AudioFrame(pcm=b"\x01\x00" * 160, sample_rate=16000, ts_ms=0)


async def test_deepgram_reconnect_deduplicates_final_events() -> None:
    def flaky_transport(
        frames: list[AudioFrame], cfg: SttConfig, attempt: int
    ) -> list[SttEvent]:
        if attempt == 0:
            raise ConnectionError("socket reset")
        return [
            SttEvent(
                is_final=True,
                text="สวัสดี",
                confidence=0.95,
                lang=cfg.lang,
                start_ms=0,
                end_ms=500,
                provider="deepgram",
            ),
            SttEvent(
                is_final=True,
                text="สวัสดี",
                confidence=0.95,
                lang=cfg.lang,
                start_ms=0,
                end_ms=500,
                provider="deepgram",
            ),
            SttEvent(
                is_final=True,
                text="ครับ",
                confidence=0.96,
                lang=cfg.lang,
                start_ms=500,
                end_ms=900,
                provider="deepgram",
            ),
        ]

    provider = DeepgramSttProvider(
        options=DeepgramStreamOptions(max_reconnects=2),
        transport=flaky_transport,
    )
    events = [ev async for ev in provider.stream(_dummy_frames(), SttConfig(lang="th"))]
    assert [ev.text for ev in events] == ["สวัสดี", "ครับ"]
