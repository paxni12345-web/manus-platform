"""Chaos test: voice network flap (reordering, drops, duplicates, latency spikes)."""

from __future__ import annotations

import pytest

from packages.realtime.audio.jitter_buffer import AudioPacket, JitterBuffer
from packages.realtime.voice.latency_budget import LatencyBudgetTracker


@pytest.mark.chaos
def test_voice_network_flap_reorders_dedupes_and_recovers_latency() -> None:
    """JitterBuffer reorders out-of-order packets, drops dupes/late, and recovers."""
    jb = JitterBuffer(capacity=8, target_delay_packets=1)

    assert jb.push(AudioPacket(seq=3, timestamp_ms=60, payload=b"p3")) is True
    assert jb.push(AudioPacket(seq=1, timestamp_ms=20, payload=b"p1")) is True
    # Duplicate seq=3 is dropped
    assert jb.push(AudioPacket(seq=3, timestamp_ms=60, payload=b"p3-dup")) is False
    assert jb.push(AudioPacket(seq=2, timestamp_ms=40, payload=b"p2")) is True

    first = jb.pop()
    assert first is not None and first.seq == 1
    # Late packet seq=0 arriving after seq=1 was popped is dropped
    assert jb.push(AudioPacket(seq=0, timestamp_ms=0, payload=b"late")) is False

    remaining = jb.drain()
    assert [p.seq for p in remaining] == [2, 3]

    tracker = LatencyBudgetTracker()
    assert tracker.record("e2e", 1450.0) is False
    assert tracker.record("e2e", 420.0) is True
    assert tracker.record("e2e", 380.0) is True
    stats = tracker.stats("e2e")
    assert stats.budget_exceeded_count == 1
    assert stats.p50_ms == 420.0
