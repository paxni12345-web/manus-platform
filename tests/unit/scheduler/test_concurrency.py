"""Unit tests for ConcurrencyGuard overlap prevention."""

from __future__ import annotations

from packages.scheduler.concurrency import ConcurrencyGuard


def test_concurrency_guard_blocks_overlap_when_at_cap() -> None:
    guard = ConcurrencyGuard()
    assert guard.acquire("s1", max_concurrent=1) is True
    assert guard.acquire("s1", max_concurrent=1) is False
    guard.release("s1")
    assert guard.acquire("s1", max_concurrent=1) is True
