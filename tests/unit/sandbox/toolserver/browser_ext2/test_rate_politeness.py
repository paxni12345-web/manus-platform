"""Unit tests for browser_ext2.rate_politeness."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.rate_politeness import (
    DomainPolicy,
    RateLimiter,
    parse_robots_txt,
)


def test_does_not_exceed_domain_rate_cap() -> None:
    now = 100.0
    limiter = RateLimiter(
        DomainPolicy(min_interval_seconds=2.0, max_concurrent=1),
        time_fn=lambda: now,
    )
    d1 = limiter.try_acquire("example.local", "/items")
    assert d1.allowed is True
    limiter.release("example.local")

    now = 100.5
    d2 = limiter.try_acquire("example.local", "/items")
    assert d2.allowed is False
    assert d2.reason == "rate_limit_cooldown"
    assert d2.wait_seconds == 1.5

    now = 102.5
    d3 = limiter.try_acquire("example.local", "/items")
    assert d3.allowed is True


def test_respects_robots_txt_disallow_and_crawl_delay() -> None:
    robots = """
    User-agent: *
    Disallow: /admin
    Crawl-delay: 5
    """
    policy = parse_robots_txt(robots)
    assert "/admin" in policy.disallowed_paths
    assert policy.crawl_delay_seconds == 5.0
    limiter = RateLimiter(time_fn=lambda: 10.0)
    limiter.set_policy("site.local", policy)
    decision = limiter.try_acquire("site.local", "/admin/users")
    assert decision.allowed is False
    assert "disallowed_by_robots" in decision.reason
