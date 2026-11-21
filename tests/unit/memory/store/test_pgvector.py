"""Unit tests for PgVectorStore SQL parameter binding and owner filtering."""

from __future__ import annotations

from typing import Any

from packages.contracts.memory import MemoryScope
from packages.memory.store.base import VectorRecord
from packages.memory.store.pgvector import PgVectorStore


class _FakeResult:
    def __init__(
        self, rows: list[tuple[Any, ...]] | None = None, rowcount: int = 0
    ) -> None:
        self._rows = rows or []
        self.rowcount = rowcount

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self._rows


class _FakeSession:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.next_rows: list[tuple[Any, ...]] = []

    async def execute(self, statement: Any, params: Any = None) -> _FakeResult:
        self.calls.append((str(statement), dict(params or {})))
        return _FakeResult(rows=self.next_rows, rowcount=1)


async def test_pgvector_store_binds_owner_and_scope_filters() -> None:
    sess = _FakeSession()
    store = PgVectorStore(sess)

    await store.upsert(
        [
            VectorRecord(
                id="c1",
                owner_id="u1",
                scope=MemoryScope.user,
                source_id="s1",
                text="hello",
                embedding=[0.5, 0.5],
            )
        ]
    )
    assert sess.calls[0][1]["owner_id"] == "u1"

    sess.next_rows = [("c1", "u1", "user", "s1", "hello", 0.91)]
    hits = await store.search(
        owner_id="u1", scope=MemoryScope.user, query_embedding=[0.5, 0.5], k=3
    )
    assert len(hits) == 1
    assert hits[0].score == 0.91
    assert "mc.owner_id = :owner_id" in sess.calls[1][0]
    assert sess.calls[1][1]["scope"] == "user"
    assert await store.delete_by_owner(owner_id="u1") == 1
