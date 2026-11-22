"""Per-channel telemetry counters and latency tracking.

Callers: Gateway, outbound queue, webhook router, worker.
Constraints: Pure in-process metrics collector with zero external dependencies.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from packages.contracts.channels import ChannelKind


@dataclass(slots=True)
class ChannelMetrics:
    """Tracks inbound/outbound volume, failures, and latency samples per channel."""

    inbound_count: dict[ChannelKind, int] = field(
        default_factory=lambda: defaultdict(int)
    )
    outbound_count: dict[ChannelKind, int] = field(
        default_factory=lambda: defaultdict(int)
    )
    failure_count: dict[ChannelKind, int] = field(
        default_factory=lambda: defaultdict(int)
    )
    latency_ms_sum: dict[ChannelKind, float] = field(
        default_factory=lambda: defaultdict(float)
    )
    latency_samples: dict[ChannelKind, int] = field(
        default_factory=lambda: defaultdict(int)
    )

    def record_inbound(self, channel: ChannelKind, *, latency_ms: float = 0.0) -> None:
        """Record an inbound message and its processing latency."""
        self.inbound_count[channel] += 1
        self.latency_ms_sum[channel] += max(0.0, latency_ms)
        self.latency_samples[channel] += 1

    def record_outbound(self, channel: ChannelKind, *, ok: bool) -> None:
        """Record an outbound delivery attempt."""
        self.outbound_count[channel] += 1
        if not ok:
            self.failure_count[channel] += 1

    def record_failure(self, channel: ChannelKind) -> None:
        """Record a channel processing failure."""
        self.failure_count[channel] += 1

    def snapshot(self, channel: ChannelKind) -> dict[str, float | int]:
        """Return aggregated metrics for `channel`."""
        samples = self.latency_samples[channel]
        avg_ms = self.latency_ms_sum[channel] / samples if samples > 0 else 0.0
        return {
            "inbound": self.inbound_count[channel],
            "outbound": self.outbound_count[channel],
            "failures": self.failure_count[channel],
            "avg_latency_ms": round(avg_ms, 2),
        }


__all__ = ["ChannelMetrics"]
