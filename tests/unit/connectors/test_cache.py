"""Unit tests for `packages.connectors.cache`."""

from __future__ import annotations

from packages.connectors.cache import ConnectorReadCache


def test_cache_stores_reads_and_invalidates_on_write() -> None:
    cache = ConnectorReadCache(ttl_seconds=60.0)
    cache.set("acc-1", "gmail_search", {"q": "invoice"}, "result-1")
    cache.set("acc-2", "gmail_search", {"q": "invoice"}, "result-2")

    assert cache.get("acc-1", "gmail_search", {"q": "invoice"}) == "result-1"
    assert cache.get("acc-2", "gmail_search", {"q": "invoice"}) == "result-2"

    evicted = cache.invalidate_account("acc-1")
    assert evicted == 1
    assert cache.get("acc-1", "gmail_search", {"q": "invoice"}) is None
    assert cache.get("acc-2", "gmail_search", {"q": "invoice"}) == "result-2"
