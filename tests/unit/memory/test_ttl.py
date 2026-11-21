"""Unit tests for memory TTL computation and expiry filtering."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from packages.contracts.common import new_ulid
from packages.contracts.memory import MemoryItem, MemoryKind, MemoryScope
from packages.memory.ttl import compute_expires_at, filter_expired_items


def test_compute_expires_at_and_filter() -> None:
    now = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)
    assert compute_expires_at(MemoryScope.user, now=now) is None
    task_exp = compute_expires_at(MemoryScope.task, now=now)
    assert task_exp == now + timedelta(days=30)

    with pytest.raises(ValueError):
        compute_expires_at(MemoryScope.user, ttl_days=0, now=now)

    active = MemoryItem(
        id=new_ulid(),
        scope=MemoryScope.task,
        kind=MemoryKind.fact,
        text="active",
        created_at=now,
        expires_at=now + timedelta(days=1),
    )
    expired = MemoryItem(
        id=new_ulid(),
        scope=MemoryScope.task,
        kind=MemoryKind.fact,
        text="expired",
        created_at=now - timedelta(days=2),
        expires_at=now - timedelta(seconds=1),
    )
    assert filter_expired_items([active, expired], now=now) == [active]
