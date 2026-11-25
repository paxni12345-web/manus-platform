"""Unit tests for LocalThaiTtsProvider."""

from __future__ import annotations

from packages.realtime.audio.frames import AudioFrame
from packages.realtime.tts.base import TtsConfig
from packages.realtime.tts.local_thai_tts import LocalThaiTtsProvider


async def test_local_thai_tts_synthesizes_thai_sentence() -> None:
    captured: list[str] = []

    def fake_synth(
        text: str, voice: str, style: str, cfg: TtsConfig
    ) -> list[AudioFrame]:
        captured.append(text)
        return [AudioFrame(pcm=b"\x01\x00" * 160, sample_rate=cfg.sample_rate)]

    provider = LocalThaiTtsProvider(synth_fn=fake_synth)
    frames = [
        f
        async for f in provider.synth_stream(
            "ยอดรวม 1,250 บาท", config=TtsConfig(lang="th")
        )
    ]
    assert len(frames) == 1
    assert "หนึ่งพันสองร้อยห้าสิบ" in captured[0]
