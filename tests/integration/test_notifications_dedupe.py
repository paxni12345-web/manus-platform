"""Integration test: notification deduplication across repeated dispatches."""

from __future__ import annotations

import pytest

from packages.notifications.dedupe import NotificationDeduper


@pytest.mark.integration
def test_notifications_dedupe_prevents_duplicate_delivery() -> None:
    deduper = NotificationDeduper()
    assert (
        deduper.check_and_mark(
            user_id="u1", channel="email", dedupe_key="task_done:t1", now=100.0
        )
        is True
    )
    assert (
        deduper.check_and_mark(
            user_id="u1", channel="email", dedupe_key="task_done:t1", now=105.0
        )
        is False
    )
    assert (
        deduper.check_and_mark(
            user_id="u1", channel="in_app", dedupe_key="task_done:t1", now=105.0
        )
        is True
    )
