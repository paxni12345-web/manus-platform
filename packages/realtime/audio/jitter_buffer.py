"""Adaptive jitter buffer for reordering out-of-order network audio packets."""

from __future__ import annotations

import heapq
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AudioPacket:
    """Network audio packet with sequence number and timestamp."""

    seq: int
    timestamp_ms: int
    payload: bytes


class JitterBuffer:
    """Sequence-ordered jitter buffer with duplicate and late-packet handling."""

    def __init__(self, capacity: int = 64, target_delay_packets: int = 2) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if target_delay_packets < 0:
            raise ValueError("target_delay_packets must be non-negative")
        self.capacity = capacity
        self.target_delay_packets = target_delay_packets
        self._heap: list[tuple[int, AudioPacket]] = []
        self._seen_seqs: set[int] = set()
        self._next_expected_seq: int | None = None

    def __len__(self) -> int:
        return len(self._heap)

    def push(self, packet: AudioPacket) -> bool:
        """Insert a packet; returns False if duplicate, too late, or dropped."""
        if self._next_expected_seq is not None and packet.seq < self._next_expected_seq:
            return False
        if packet.seq in self._seen_seqs:
            return False
        if len(self._heap) >= self.capacity:
            # Drop oldest if buffer overflows.
            _, dropped = heapq.heappop(self._heap)
            self._seen_seqs.discard(dropped.seq)
        heapq.heappush(self._heap, (packet.seq, packet))
        self._seen_seqs.add(packet.seq)
        return True

    def pop(self, force: bool = False) -> AudioPacket | None:
        """Pop the next in-order packet if target delay is met (or force=True)."""
        if not self._heap:
            return None
        if not force and len(self._heap) <= self.target_delay_packets:
            return None

        seq, packet = heapq.heappop(self._heap)
        self._seen_seqs.discard(seq)
        if self._next_expected_seq is None or seq >= self._next_expected_seq:
            self._next_expected_seq = seq + 1
        return packet

    def drain(self) -> list[AudioPacket]:
        """Drain all buffered packets in ascending sequence order."""
        out: list[AudioPacket] = []
        while self._heap:
            pkt = self.pop(force=True)
            if pkt is not None:
                out.append(pkt)
        return out

    def reset(self) -> None:
        """Clear all buffered packets and sequence state."""
        self._heap.clear()
        self._seen_seqs.clear()
        self._next_expected_seq = None
