"""AudioFrame data model and PCM16 manipulation helpers."""

from __future__ import annotations

import math
import struct
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AudioFrame:
    """Immutable 16-bit signed little-endian PCM audio frame."""

    pcm: bytes
    sample_rate: int
    channels: int = 1
    ts_ms: int = 0

    def __post_init__(self) -> None:
        if self.sample_rate <= 0:
            raise ValueError(f"sample_rate must be positive, got {self.sample_rate}")
        if self.channels not in (1, 2):
            raise ValueError(f"channels must be 1 or 2, got {self.channels}")
        if self.ts_ms < 0:
            raise ValueError(f"ts_ms must be non-negative, got {self.ts_ms}")
        frame_width = 2 * self.channels
        if len(self.pcm) % frame_width != 0:
            raise ValueError(
                f"pcm byte length {len(self.pcm)} must be divisible by {frame_width}"
            )

    @property
    def num_samples_per_channel(self) -> int:
        """Return number of samples per channel in this frame."""
        return len(self.pcm) // (2 * self.channels)

    @property
    def duration_ms(self) -> float:
        """Return frame duration in milliseconds."""
        return (self.num_samples_per_channel * 1000.0) / self.sample_rate


def pcm16_to_samples(pcm: bytes) -> list[int]:
    """Unpack little-endian signed 16-bit PCM bytes into integer samples."""
    if len(pcm) % 2 != 0:
        raise ValueError(f"PCM16 byte length must be even, got {len(pcm)}")
    if not pcm:
        return []
    count = len(pcm) // 2
    return list(struct.unpack(f"<{count}h", pcm))


def samples_to_pcm16(samples: Sequence[int]) -> bytes:
    """Pack integer samples into clamped little-endian signed 16-bit PCM bytes."""
    if not samples:
        return b""
    clamped = [max(-32768, min(32767, int(s))) for s in samples]
    return struct.pack(f"<{len(clamped)}h", *clamped)


def frame_duration_ms(frame: AudioFrame) -> float:
    """Return the duration of an AudioFrame in milliseconds."""
    return frame.duration_ms


def mix_to_mono(frame: AudioFrame) -> AudioFrame:
    """Convert a stereo AudioFrame to mono by averaging left and right channels."""
    if frame.channels == 1:
        return frame
    samples = pcm16_to_samples(frame.pcm)
    mono = [(samples[i] + samples[i + 1]) // 2 for i in range(0, len(samples), 2)]
    return AudioFrame(
        pcm=samples_to_pcm16(mono),
        sample_rate=frame.sample_rate,
        channels=1,
        ts_ms=frame.ts_ms,
    )


def concat_frames(frames: Sequence[AudioFrame]) -> AudioFrame:
    """Concatenate compatible AudioFrames into a single AudioFrame."""
    if not frames:
        raise ValueError("concat_frames requires at least one frame")
    first = frames[0]
    for frame in frames[1:]:
        if frame.sample_rate != first.sample_rate:
            raise ValueError("All frames must share the same sample_rate")
        if frame.channels != first.channels:
            raise ValueError("All frames must share the same channels")
    return AudioFrame(
        pcm=b"".join(f.pcm for f in frames),
        sample_rate=first.sample_rate,
        channels=first.channels,
        ts_ms=first.ts_ms,
    )


def slice_frame(frame: AudioFrame, start_ms: int, end_ms: int) -> AudioFrame:
    """Slice an AudioFrame between start_ms and end_ms (relative to frame start)."""
    if start_ms < 0 or end_ms < start_ms:
        raise ValueError(f"Invalid slice range [{start_ms}, {end_ms}]")
    bytes_per_sample_frame = 2 * frame.channels
    start_idx = int((start_ms / 1000.0) * frame.sample_rate) * bytes_per_sample_frame
    end_idx = int((end_ms / 1000.0) * frame.sample_rate) * bytes_per_sample_frame
    start_idx = min(start_idx, len(frame.pcm))
    end_idx = min(end_idx, len(frame.pcm))
    return AudioFrame(
        pcm=frame.pcm[start_idx:end_idx],
        sample_rate=frame.sample_rate,
        channels=frame.channels,
        ts_ms=frame.ts_ms + start_ms,
    )


def chunk_frame(frame: AudioFrame, chunk_ms: int) -> list[AudioFrame]:
    """Split an AudioFrame into fixed-duration chunks (last chunk may be shorter)."""
    if chunk_ms <= 0:
        raise ValueError(f"chunk_ms must be positive, got {chunk_ms}")
    if not frame.pcm:
        return []
    samples_per_chunk = max(1, int((chunk_ms / 1000.0) * frame.sample_rate))
    bytes_per_chunk = samples_per_chunk * 2 * frame.channels
    chunks: list[AudioFrame] = []
    offset_ms = 0
    for idx in range(0, len(frame.pcm), bytes_per_chunk):
        sub_pcm = frame.pcm[idx : idx + bytes_per_chunk]
        chunks.append(
            AudioFrame(
                pcm=sub_pcm,
                sample_rate=frame.sample_rate,
                channels=frame.channels,
                ts_ms=frame.ts_ms + offset_ms,
            )
        )
        offset_ms += chunk_ms
    return chunks


def rms_energy(frame: AudioFrame) -> float:
    """Compute normalized RMS energy in [0.0, 1.0] for an AudioFrame."""
    samples = pcm16_to_samples(frame.pcm)
    if not samples:
        return 0.0
    mean_sq = sum(s * s for s in samples) / len(samples)
    return min(1.0, math.sqrt(mean_sq) / 32768.0)
