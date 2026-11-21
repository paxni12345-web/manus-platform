"""Unit tests for memory items, sensitivity, expiry, queries, and citations.

Target: packages/contracts/memory.py.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.memory import (
    Citation,
    MemoryItem,
    MemoryKind,
    MemoryQuery,
    MemoryScope,
    MemorySensitivity,
    RetrievedChunk,
)


def test_memory_item_expiry_and_sensitivity() -> None:
    """MemoryItem detects past expires_at and validates sensitivity enum."""
    now = utc_now()
    expired_item = MemoryItem(
        id=new_ulid(),
        scope=MemoryScope.user,
        kind=MemoryKind.preference,
        text="Prefers Thai responses",
        sensitivity=MemorySensitivity.confidential,
        created_at=now - timedelta(days=2),
        expires_at=now - timedelta(seconds=1),
    )
    assert expired_item.is_expired(now=now) is True

    active_item = MemoryItem(
        id=new_ulid(),
        scope=MemoryScope.org,
        kind=MemoryKind.fact,
        text="HQ is in Bangkok",
        created_at=now,
        expires_at=now + timedelta(days=1),
    )
    assert active_item.is_expired(now=now) is False

    with pytest.raises(ValidationError):
        MemoryItem(
            id=new_ulid(),
            scope=MemoryScope.user,
            kind=MemoryKind.fact,
            text="bad",
            sensitivity="top_secret",  # type: ignore[arg-type]
            created_at=now,
        )


def test_memory_query_clamps_k_and_retrieved_chunk_citation() -> None:
    """MemoryQuery clamps k <= 20 and RetrievedChunk preserves Citation."""
    q = MemoryQuery(text="quarterly revenue", k=100, scope=MemoryScope.org)
    assert q.k == 20

    chunk = RetrievedChunk(
        text="Q3 revenue grew 18%",
        score=0.92,
        citation=Citation(
            source_id="doc-1",
            title="Q3 Report",
            path="reports/q3.pdf",
            page=4,
            span="p.4 para 2",
        ),
    )
    assert chunk.citation.page == 4
