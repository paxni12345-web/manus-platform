"""Unit tests for apps.worker.queue.idempotency_store deduplication and TTL markers.

Verifies atomic SET NX EX acquisition, duplicate skipping, state progression from
processing to completed, explicit release for retry before side effects, and validation.
"""

from __future__ import annotations

from typing import Any

import fakeredis.aioredis
import pytest

from apps.worker.queue.idempotency_store import (
    DEFAULT_IDEMPOTENCY_PREFIX,
    IdempotencyStore,
)


@pytest.mark.asyncio
async def test_idempotency_store_skips_duplicates_tracks_state_and_sets_ttl() -> None:
    redis: Any = fakeredis.aioredis.FakeRedis()
    store = IdempotencyStore(redis, default_ttl_seconds=120)

    key = "task.run:01ARZ3NDEKTSV4RRFFQ69G5FTK:1"
    assert store.make_key(key) == f"{DEFAULT_IDEMPOTENCY_PREFIX}{key}"
    assert await store.is_duplicate(key) is False
    assert await store.get_state(key) is None

    # 1. First acquire claims the key with TTL.
    assert await store.acquire(key, ttl_seconds=90) is True
    assert await store.is_duplicate(key) is True
    assert await store.get_state(key) == "processing"
    ttl = await redis.ttl(store.make_key(key))
    assert 0 < ttl <= 90

    # 2. Second acquire for the same key is rejected as a duplicate.
    assert await store.acquire(key) is False

    # 3. Mark completed updates state while preserving TTL semantics.
    await store.mark_completed(key, ttl_seconds=300, result_ref="run-ok")
    assert await store.get_state(key) == "completed:run-ok"
    assert await store.acquire(key) is False

    # 4. Explicit release clears the marker so a retry can re-acquire.
    assert await store.release(key) is True
    assert await store.release(key) is False
    assert await store.is_duplicate(key) is False
    assert await store.acquire(key) is True

    # 5. Blank keys and non-positive TTLs raise ValueError.
    with pytest.raises(ValueError, match="not be empty"):
        store.make_key("   ")
    with pytest.raises(ValueError, match="positive"):
        await store.acquire("valid-key", ttl_seconds=0)
    with pytest.raises(ValueError, match="positive"):
        IdempotencyStore(redis, default_ttl_seconds=0)

    await redis.aclose()
