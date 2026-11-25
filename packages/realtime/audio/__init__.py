"""Pure-Python realtime audio DSP primitives."""

from __future__ import annotations

from packages.realtime.audio.codecs import (
    CodecName,
    decode_alaw,
    decode_audio,
    decode_ulaw,
    encode_alaw,
    encode_audio,
    encode_ulaw,
)
from packages.realtime.audio.endpointing import (
    EndpointConfig,
    EndpointDecision,
    EndpointDetector,
)
from packages.realtime.audio.frames import (
    AudioFrame,
    chunk_frame,
    concat_frames,
    frame_duration_ms,
    mix_to_mono,
    pcm16_to_samples,
    rms_energy,
    samples_to_pcm16,
    slice_frame,
)
from packages.realtime.audio.jitter_buffer import AudioPacket, JitterBuffer
from packages.realtime.audio.noise import (
    NoiseSuppressorConfig,
    NoiseSuppressorProtocol,
    SpectralGateNoiseSuppressor,
)
from packages.realtime.audio.resample import (
    SUPPORTED_SAMPLE_RATES,
    compute_snr_db,
    resample_frame,
    resample_pcm16,
)
from packages.realtime.audio.vad import VadConfig, VadDecision, VoiceActivityDetector

__all__ = [
    "AudioFrame",
    "AudioPacket",
    "CodecName",
    "EndpointConfig",
    "EndpointDecision",
    "EndpointDetector",
    "JitterBuffer",
    "NoiseSuppressorConfig",
    "NoiseSuppressorProtocol",
    "SUPPORTED_SAMPLE_RATES",
    "SpectralGateNoiseSuppressor",
    "VadConfig",
    "VadDecision",
    "VoiceActivityDetector",
    "chunk_frame",
    "compute_snr_db",
    "concat_frames",
    "decode_alaw",
    "decode_audio",
    "decode_ulaw",
    "encode_alaw",
    "encode_audio",
    "encode_ulaw",
    "frame_duration_ms",
    "mix_to_mono",
    "pcm16_to_samples",
    "resample_frame",
    "resample_pcm16",
    "rms_energy",
    "samples_to_pcm16",
    "slice_frame",
]
