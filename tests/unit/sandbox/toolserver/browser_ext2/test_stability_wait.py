"""Unit tests for browser_ext2.stability_wait."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.stability_wait import (
    StabilityConfig,
    StabilityProbe,
    wait_until_stable,
)


def test_does_not_settle_before_page_is_quiet() -> None:
    probes = [
        StabilityProbe(pending_requests=2, dom_mutations=1),
        StabilityProbe(pending_requests=1, dom_mutations=0),
        StabilityProbe(pending_requests=0, dom_mutations=0),
        StabilityProbe(pending_requests=0, dom_mutations=0),
        StabilityProbe(pending_requests=0, dom_mutations=0),
    ]
    res = wait_until_stable(
        probes,
        StabilityConfig(quiet_window_ms=150, max_wait_ms=1000, poll_interval_ms=50),
    )
    assert res.settled is True
    assert res.elapsed_ms >= 200
    assert res.reason == "page_settled"


def test_respects_max_wait_cap_when_never_quiet() -> None:
    busy = [StabilityProbe(pending_requests=3, active_animations=1)]
    res = wait_until_stable(
        busy,
        StabilityConfig(quiet_window_ms=150, max_wait_ms=300, poll_interval_ms=50),
    )
    assert res.settled is False
    assert res.elapsed_ms == 300
    assert "pending_requests" in res.reason
