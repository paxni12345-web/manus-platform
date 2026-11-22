"""Unit tests for KeyPool rotation, cooldown, and banning."""

from __future__ import annotations

from packages.llm.keys.key_pool import KeyPool, KeyStatus


def test_banned_and_rate_limited_keys_are_skipped() -> None:
    now = 100.0
    pool = KeyPool(clock_fn=lambda: now)
    pool.register("groq", "k1", "gsk-secret-1")
    pool.register("groq", "k2", "gsk-secret-2")
    pool.register("groq", "k3", "gsk-secret-3")

    pool.ban_key("groq", "k1", reason="revoked")
    assert pool.status_of("groq", "k1") == KeyStatus.banned

    pool.mark_rate_limited("groq", "k2", cooldown_seconds=30.0)
    assert pool.status_of("groq", "k2") == KeyStatus.cooling_down

    # Only k3 is active
    slot = pool.acquire("groq")
    assert slot is not None
    assert slot.key_id == "k3"
    assert slot.get_plaintext() == "gsk-secret-3"

    # After cooldown expires, k2 becomes active again; k1 stays banned
    now = 135.0
    assert pool.status_of("groq", "k2") == KeyStatus.active
    assert pool.status_of("groq", "k1") == KeyStatus.banned
    ids = {pool.acquire("groq").key_id for _ in range(4)}  # type: ignore[union-attr]
    assert ids == {"k2", "k3"}
