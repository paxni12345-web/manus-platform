"""Unit tests for `packages.notifications.rate_limit`."""

from __future__ import annotations

from packages.notifications.rate_limit import NotificationRateLimiter


def test_notification_rate_limiter_caps_bursts() -> None:
    rl = NotificationRateLimiter(max_per_window=2, window_seconds=60.0)
    assert rl.allow(user_id="u1", channel="email", now=10.0) is True
    assert rl.allow(user_id="u1", channel="email", now=11.0) is True
    assert rl.allow(user_id="u1", channel="email", now=12.0) is False
    assert rl.allow(user_id="u1", channel="email", now=71.0) is True
