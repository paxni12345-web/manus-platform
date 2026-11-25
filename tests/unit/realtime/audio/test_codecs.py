"""Unit tests for audio codecs round-trip."""

from __future__ import annotations

import math

import pytest

from packages.realtime.audio.codecs import CodecName, decode_audio, encode_audio
from packages.realtime.audio.frames import (
    AudioFrame,
    pcm16_to_samples,
    samples_to_pcm16,
)
from packages.realtime.audio.resample import compute_snr_db


@pytest.mark.parametrize("codec", ["pcm16", "pcmu", "ulaw", "pcma", "opus"])
def test_codec_round_trip(codec: CodecName) -> None:
    samples = [int(12000 * math.sin(2 * math.pi * 440 * i / 16000)) for i in range(320)]
    frame = AudioFrame(pcm=samples_to_pcm16(samples), sample_rate=16000, channels=1)
    encoded = encode_audio(frame, codec)
    decoded = decode_audio(encoded, codec, sample_rate=16000, channels=1)
    assert decoded.sample_rate == 16000
    assert decoded.channels == 1
    out_samples = pcm16_to_samples(decoded.pcm)
    assert len(out_samples) == len(samples)
    snr = compute_snr_db(samples, out_samples)
    assert snr > 30.0
