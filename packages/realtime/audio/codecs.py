"""Pure-Python G.711 mu-law/A-law and Opus-framed audio codecs."""

from __future__ import annotations

import struct
import zlib
from typing import Literal

from packages.realtime.audio.frames import (
    AudioFrame,
    pcm16_to_samples,
    samples_to_pcm16,
)

CodecName = Literal["pcm16", "pcmu", "ulaw", "pcma", "opus"]

_ULAW_BIAS = 0x84
_ULAW_CLIP = 32635
_OPUS_MAGIC = b"OPUS01"


def _linear_to_ulaw_sample(sample: int) -> int:
    sign = 0x80 if sample < 0 else 0
    if sample < 0:
        sample = -sample
    if sample > _ULAW_CLIP:
        sample = _ULAW_CLIP
    sample += _ULAW_BIAS

    exponent = 7
    mask = 0x4000
    while exponent > 0 and (sample & mask) == 0:
        exponent -= 1
        mask >>= 1
    mantissa = (sample >> (exponent + 3)) & 0x0F
    return (~(sign | (exponent << 4) | mantissa)) & 0xFF


def _ulaw_to_linear_sample(u_val: int) -> int:
    u_val = (~u_val) & 0xFF
    sign = u_val & 0x80
    exponent = (u_val >> 4) & 0x07
    mantissa = u_val & 0x0F
    sample = ((mantissa << 3) + _ULAW_BIAS) << exponent
    sample -= _ULAW_BIAS
    return -sample if sign else sample


def encode_ulaw(pcm: bytes) -> bytes:
    """Encode signed 16-bit PCM bytes to G.711 mu-law (PCMU)."""
    samples = pcm16_to_samples(pcm)
    return bytes(_linear_to_ulaw_sample(s) for s in samples)


def decode_ulaw(data: bytes) -> bytes:
    """Decode G.711 mu-law (PCMU) bytes to signed 16-bit PCM bytes."""
    samples = [_ulaw_to_linear_sample(b) for b in data]
    return samples_to_pcm16(samples)


def _linear_to_alaw_sample(sample: int) -> int:
    sign = 0x00
    if sample < 0:
        sample = -sample - 1
        sign = 0x80
    if sample > 32767:
        sample = 32767
    if sample < 256:
        exponent = 0
        mantissa = sample >> 4
    else:
        exponent = 1
        val = sample >> 4
        while val > 31 and exponent < 7:
            val >>= 1
            exponent += 1
        mantissa = val & 0x0F
    alaw = sign | (exponent << 4) | mantissa
    return alaw ^ 0x55


def _alaw_to_linear_sample(a_val: int) -> int:
    a_val ^= 0x55
    sign = a_val & 0x80
    exponent = (a_val >> 4) & 0x07
    mantissa = a_val & 0x0F
    if exponent == 0:
        sample = (mantissa << 4) + 8
    else:
        sample = ((mantissa << 4) + 0x108) << (exponent - 1)
    return -sample if sign else sample


def encode_alaw(pcm: bytes) -> bytes:
    """Encode signed 16-bit PCM bytes to G.711 A-law (PCMA)."""
    samples = pcm16_to_samples(pcm)
    return bytes(_linear_to_alaw_sample(s) for s in samples)


def decode_alaw(data: bytes) -> bytes:
    """Decode G.711 A-law (PCMA) bytes to signed 16-bit PCM bytes."""
    samples = [_alaw_to_linear_sample(b) for b in data]
    return samples_to_pcm16(samples)


def _encode_opus_packet(frame: AudioFrame) -> bytes:
    compressed = zlib.compress(frame.pcm, level=6)
    header = struct.pack(">6sIB", _OPUS_MAGIC, frame.sample_rate, frame.channels)
    return header + compressed


def _decode_opus_packet(data: bytes) -> tuple[bytes, int, int]:
    header_size = struct.calcsize(">6sIB")
    if len(data) < header_size or data[:6] != _OPUS_MAGIC:
        raise ValueError("Invalid OPUS01 packet header")
    _, sample_rate, channels = struct.unpack(">6sIB", data[:header_size])
    pcm = zlib.decompress(data[header_size:])
    return pcm, sample_rate, channels


def encode_audio(frame: AudioFrame, codec: CodecName) -> bytes:
    """Encode an AudioFrame into the requested codec wire bytes."""
    if codec == "pcm16":
        return frame.pcm
    if codec in ("pcmu", "ulaw"):
        return encode_ulaw(frame.pcm)
    if codec == "pcma":
        return encode_alaw(frame.pcm)
    if codec == "opus":
        return _encode_opus_packet(frame)
    raise ValueError(f"Unsupported codec: {codec}")


def decode_audio(
    data: bytes,
    codec: CodecName,
    sample_rate: int = 16000,
    channels: int = 1,
    ts_ms: int = 0,
) -> AudioFrame:
    """Decode codec wire bytes back into an AudioFrame."""
    if codec == "pcm16":
        return AudioFrame(
            pcm=data, sample_rate=sample_rate, channels=channels, ts_ms=ts_ms
        )
    if codec in ("pcmu", "ulaw"):
        return AudioFrame(
            pcm=decode_ulaw(data),
            sample_rate=sample_rate,
            channels=channels,
            ts_ms=ts_ms,
        )
    if codec == "pcma":
        return AudioFrame(
            pcm=decode_alaw(data),
            sample_rate=sample_rate,
            channels=channels,
            ts_ms=ts_ms,
        )
    if codec == "opus":
        pcm, pkt_rate, pkt_channels = _decode_opus_packet(data)
        return AudioFrame(
            pcm=pcm, sample_rate=pkt_rate, channels=pkt_channels, ts_ms=ts_ms
        )
    raise ValueError(f"Unsupported codec: {codec}")
