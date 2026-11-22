"""Unit tests for `packages.notifications.dedupe`."""

from __future__ import annotations

from packages.notifications.dedupe import NotificationDeduper


def test_deduper_blocks_duplicates_within_window_and_allows_after() -> None:
    deduper = NotificationDeduper(window_seconds=60.0)
    assert (
        deduper.check_and_mark(
            user_id="u1", channel="email", dedupe_key="k1", now=100.0
        )
        is True
    )
    assert (
        deduper.check_and_mark(
            user_id="u1", channel="email", dedupe_key="k1", now=120.0
        )
        is False
    )
    assert (
        deduper.check_and_mark(
            user_id="u1", channel="email", dedupe_key="k1", now=161.0
        )
        is True
    )
