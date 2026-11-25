"""Unit tests for JitterBuffer packet reordering."""

from __future__ import annotations

from packages.realtime.audio.jitter_buffer import AudioPacket, JitterBuffer


def test_jitter_buffer_reorders_out_of_order_packets() -> None:
    jb = JitterBuffer(capacity=16, target_delay_packets=2)
    assert jb.push(AudioPacket(seq=3, timestamp_ms=60, payload=b"c")) is True
    assert jb.push(AudioPacket(seq=1, timestamp_ms=20, payload=b"a")) is True
    # Duplicate is rejected
    assert jb.push(AudioPacket(seq=1, timestamp_ms=20, payload=b"a")) is False
    assert jb.push(AudioPacket(seq=2, timestamp_ms=40, payload=b"b")) is True

    first = jb.pop()
    assert first is not None
    assert first.seq == 1
    assert first.payload == b"a"

    rest = jb.drain()
    assert [p.seq for p in rest] == [2, 3]
    # Late packet with seq < next_expected_seq is rejected
    assert jb.push(AudioPacket(seq=1, timestamp_ms=20, payload=b"late")) is False
