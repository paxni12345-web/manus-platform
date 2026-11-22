"""Unit tests for apps/api/middleware/idempotency.py."""

from __future__ import annotations

import pytest

from apps.api.middleware.idempotency import IdempotencyStore
from packages.contracts.errors import AppError, ErrorCode


def test_idempotency_store_replays_conflicts_and_expires() -> None:
    """Replays matching payload, rejects mismatched payload, and expires after 24h."""
    now = [100.0]
    store = IdempotencyStore(ttl_seconds=86_400, _clock=lambda: now[0])
    h1 = store.hash_payload(b'{"a":1}')
    h2 = store.hash_payload(b'{"a":2}')

    assert store.lookup(scope_key="u1:k1", request_hash=h1) is None
    store.store(scope_key="u1:k1", request_hash=h1, status_code=201, body={"id": "t1"})

    hit = store.lookup(scope_key="u1:k1", request_hash=h1)
    assert hit is not None and hit.status_code == 201

    with pytest.raises(AppError) as exc_info:
        store.lookup(scope_key="u1:k1", request_hash=h2)
    assert exc_info.value.code == ErrorCode.INVALID_TRANSITION

    now[0] += 86_401.0
    assert store.lookup(scope_key="u1:k1", request_hash=h1) is None
