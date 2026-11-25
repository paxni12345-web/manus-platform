"""Unit tests for packages.channels.line_ext.profile_cache."""

from __future__ import annotations

from packages.channels.line_ext.profile_cache import ProfileCache


def test_profile_cache_respects_consent_and_delete() -> None:
    cache = ProfileCache(default_ttl_seconds=300)
    assert cache.put("U1", "Somchai", consented=False) is None
    assert cache.get("U1") is None

    entry = cache.put("U1", "Somchai", consented=True)
    assert entry is not None
    assert cache.get("U1") is not None

    assert cache.delete("U1") is True
    assert cache.get("U1") is None
