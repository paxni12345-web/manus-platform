"""Unit tests for latest-wins memory consolidation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from packages.contracts.common import new_ulid
from packages.contracts.memory import MemoryItem, MemoryKind, MemoryScope
from packages.memory.user_memory.consolidator import consolidate_memories


def test_consolidate_memories_keeps_latest_per_topic() -> None:
    t0 = datetime(2026, 11, 20, 10, 0, tzinfo=UTC)
    old = MemoryItem(
        id=new_ulid(),
        scope=MemoryScope.user,
        kind=MemoryKind.preference,
        text="language: English",
        created_at=t0,
    )
    newer = MemoryItem(
        id=new_ulid(),
        scope=MemoryScope.user,
        kind=MemoryKind.preference,
        text="language: Thai",
        created_at=t0 + timedelta(hours=1),
    )
    result = consolidate_memories([old, newer])
    assert len(result) == 1
    assert result[0].text == "language: Thai"
