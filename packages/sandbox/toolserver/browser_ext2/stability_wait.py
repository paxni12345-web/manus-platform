"""Page stability waiter with bounded timeout across network/DOM/animation/lazy-load.

Callers: browser_ext2 action_verifier, retry_strategies.
Constraints: ADR-003 compliant; deterministic offline probe evaluation.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StabilityProbe:
    """Snapshot of in-flight page activity at a given poll tick."""

    pending_requests: int = 0
    dom_mutations: int = 0
    active_animations: int = 0
    lazy_images_pending: int = 0

    @property
    def is_quiet(self) -> bool:
        """Return True when no network, DOM, animation, or lazy-load work remains."""
        return (
            self.pending_requests <= 0
            and self.dom_mutations <= 0
            and self.active_animations <= 0
            and self.lazy_images_pending <= 0
        )


@dataclass(frozen=True, slots=True)
class StabilityConfig:
    """Configuration for bounded stability waiting."""

    quiet_window_ms: int = 200
    max_wait_ms: int = 5000
    poll_interval_ms: int = 50


@dataclass(frozen=True, slots=True)
class StabilityResult:
    """Outcome of waiting for page stability."""

    settled: bool
    elapsed_ms: int
    reason: str
    checks: int


def wait_until_stable(
    probes: Sequence[StabilityProbe] | Callable[[int], StabilityProbe],
    config: StabilityConfig | None = None,
) -> StabilityResult:
    """Wait until probes stay quiet for quiet_window_ms or max_wait_ms is reached."""
    cfg = config or StabilityConfig()
    step_ms = max(1, cfg.poll_interval_ms)
    max_wait = max(step_ms, cfg.max_wait_ms)
    quiet_needed = max(step_ms, cfg.quiet_window_ms)

    elapsed = 0
    quiet_streak = 0
    checks = 0
    last_probe = StabilityProbe()

    while elapsed <= max_wait:
        if callable(probes):
            probe = probes(checks)
        else:
            idx = min(checks, len(probes) - 1) if probes else 0
            probe = probes[idx] if probes else StabilityProbe()
        last_probe = probe
        checks += 1

        if probe.is_quiet:
            quiet_streak += step_ms
            if quiet_streak >= quiet_needed:
                return StabilityResult(
                    settled=True,
                    elapsed_ms=elapsed,
                    reason="page_settled",
                    checks=checks,
                )
        else:
            quiet_streak = 0

        if elapsed + step_ms > max_wait:
            break
        elapsed += step_ms

    busy_reasons: list[str] = []
    if last_probe.pending_requests > 0:
        busy_reasons.append("pending_requests")
    if last_probe.dom_mutations > 0:
        busy_reasons.append("dom_mutations")
    if last_probe.active_animations > 0:
        busy_reasons.append("active_animations")
    if last_probe.lazy_images_pending > 0:
        busy_reasons.append("lazy_images_pending")
    reason = "timeout:" + ",".join(busy_reasons) if busy_reasons else "timeout"
    return StabilityResult(
        settled=False,
        elapsed_ms=max_wait,
        reason=reason,
        checks=checks,
    )
