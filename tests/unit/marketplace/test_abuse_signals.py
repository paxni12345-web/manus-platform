"""Unit tests for marketplace abuse signal detection."""

from __future__ import annotations

from datetime import timedelta

from packages.contracts.common import utc_now
from packages.marketplace.abuse_signals import (
    InstallEvent,
    ReviewEvent,
    detect_abuse_signals,
)


def test_detects_fake_review_brigade_and_install_spike() -> None:
    now = utc_now()
    reviews = [
        ReviewEvent(
            listing_id="lst-1",
            author_id=f"bot-{i}",
            rating=5,
            created_at=now + timedelta(seconds=i * 10),
            ip_prefix="203.0.113.0/24",
        )
        for i in range(6)
    ]
    installs = [
        InstallEvent(
            listing_id="lst-1",
            workspace_id=f"ws-{i}",
            created_at=now + timedelta(seconds=i * 5),
        )
        for i in range(25)
    ]
    signals = detect_abuse_signals(
        listing_id="lst-1", reviews=reviews, installs=installs
    )
    types = {s.signal_type for s in signals}
    assert "review_burst" in types
    assert "coordinated_ip_reviews" in types
    assert "install_spike" in types
