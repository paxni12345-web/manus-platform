"""Chaos test: BM25 fallback continues serving when pgvector store fails."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from packages.contracts.common import JsonDict
from packages.contracts.memory import MemoryQuery, MemoryScope
from packages.memory.embeddings.base import FakeEmbeddingProvider
from packages.memory.retrieval.bm25 import BM25Document, BM25Index
from packages.memory.retrieval.citations import build_citation
from packages.memory.store.base import VectorRecord, VectorSearchHit


class _DownVectorStore:
    async def upsert(self, records: Sequence[VectorRecord]) -> int:
        _ = records
        raise ConnectionError("pgvector connection refused")

    async def search(
        self,
        *,
        owner_id: str,
        scope: MemoryScope | None,
        query_embedding: Sequence[float],
        k: int = 5,
        filters: JsonDict | None = None,
    ) -> list[VectorSearchHit]:
        _ = (owner_id, scope, query_embedding, k, filters)
        raise ConnectionError("pgvector connection refused")

    async def delete_by_source(self, *, owner_id: str, source_id: str) -> int:
        _ = (owner_id, source_id)
        return 0

    async def delete_by_owner(self, *, owner_id: str) -> int:
        _ = owner_id
        return 0


@pytest.mark.chaos
async def test_bm25_serves_results_when_pgvector_is_down() -> None:
    store = _DownVectorStore()
    bm25 = BM25Index()
    bm25.add(
        [
            BM25Document(
                id="c1",
                owner_id="u1",
                scope=MemoryScope.user,
                source_id="doc-1",
                text="Disaster recovery runbook for pgvector outage",
                metadata={"title": "Runbook"},
            )
        ]
    )
    embedder = FakeEmbeddingProvider()
    q_vec = (await embedder.embed(["pgvector outage"]))[0]

    with pytest.raises(ConnectionError):
        await store.search(
            owner_id="u1", scope=MemoryScope.user, query_embedding=q_vec, k=3
        )

    bm25_hits = bm25.search(
        owner_id="u1",
        scope=MemoryScope.user,
        query=MemoryQuery(text="pgvector outage", k=3).text,
        k=3,
    )
    assert len(bm25_hits) == 1
    cit = build_citation(
        source_id=bm25_hits[0].document.source_id,
        text=bm25_hits[0].document.text,
        metadata=bm25_hits[0].document.metadata,
    )
    assert cit.title == "Runbook"
