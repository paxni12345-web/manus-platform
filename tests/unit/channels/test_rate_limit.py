"""Unit tests for ChannelRateLimiter."""

from __future__ import annotations

from packages.channels.rate_limit import ChannelRateLimiter
from packages.contracts.channels import ChannelKind


def test_rate_limiter_returns_polite_rejection_when_exceeded() -> None:
    limiter = ChannelRateLimiter(
        user_limit=2, channel_limit=10, org_limit=10, window_seconds=60
    )
    d1 = limiter.check_and_consume(
        channel=ChannelKind.web_widget, external_user="v1", now_ts=10.0
    )
    d2 = limiter.check_and_consume(
        channel=ChannelKind.web_widget, external_user="v1", now_ts=11.0
    )
    d3 = limiter.check_and_consume(
        channel=ChannelKind.web_widget, external_user="v1", now_ts=12.0
    )
    assert d1.allowed is True
    assert d2.allowed is True
    assert d3.allowed is False
    assert "user limit reached" in d3.polite_message
