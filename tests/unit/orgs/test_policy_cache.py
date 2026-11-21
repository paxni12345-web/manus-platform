"""Unit tests for packages/orgs/policy_cache.py."""

from __future__ import annotations

import pytest

from packages.contracts.org import OrgPolicy
from packages.orgs.policy_cache import INVALIDATION_CHANNEL, PolicyCache


class _FakeBus:
    def __init__(self) -> None:
        self.published: list[tuple[str, str]] = []

    async def publish(self, channel: str, message: str) -> int:
        self.published.append((channel, message))
        return 1


@pytest.mark.asyncio
async def test_policy_cache_invalidation_and_ttl() -> None:
    now = 100.0
    bus = _FakeBus()
    cache = PolicyCache(ttl_seconds=5.0, bus=bus, clock=lambda: now)
    loads = 0

    async def loader(_org_id: str) -> OrgPolicy:
        nonlocal loads
        loads += 1
        return OrgPolicy(allowed_tools=["web_search"], version=loads)

    p1 = await cache.get_or_load("org-1", loader)
    p2 = await cache.get_or_load("org-1", loader)
    assert p1.version == 1 and p2.version == 1
    assert loads == 1

    await cache.invalidate("org-1")
    assert bus.published == [(INVALIDATION_CHANNEL, "org-1")]
    p3 = await cache.get_or_load("org-1", loader)
    assert p3.version == 2

    now += 6.0
    p4 = await cache.get_or_load("org-1", loader)
    assert p4.version == 3
