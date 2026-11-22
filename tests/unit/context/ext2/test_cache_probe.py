"""Tests for CacheProbe."""

from __future__ import annotations

import pytest

from packages.context.ext2.cache_probe import CacheProbe
from packages.contracts.llm import Usage


def test_cache_probe_matches_provider_usage_metrics() -> None:
    """CacheProbe aggregates usage and computes exact hit_rate per model."""
    probe = CacheProbe()
    probe.record(
        "anthropic",
        "claude-sonnet-4",
        Usage(
            tokens_in=200, tokens_out=50, cache_read_tokens=800, cache_write_tokens=100
        ),
    )
    probe.record(
        "anthropic",
        "claude-sonnet-4",
        Usage(
            tokens_in=100, tokens_out=40, cache_read_tokens=900, cache_write_tokens=0
        ),
    )
    report = probe.report(provider="anthropic", model="claude-sonnet-4")
    assert report.calls == 2
    assert report.total_tokens_in == 300
    assert report.total_cache_read_tokens == 1700
    assert report.total_cache_write_tokens == 100
    assert report.hit_rate == pytest.approx(1700 / 2000)
