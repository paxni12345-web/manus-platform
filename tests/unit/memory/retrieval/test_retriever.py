"""Unit tests for HybridRetriever RRF + rerank + MMR + owner isolation."""

from __future__ import annotations

from packages.contracts.memory import MemoryQuery, MemoryScope
from packages.memory.embeddings.base import FakeEmbeddingProvider
from packages.memory.metrics import MemoryMetrics
from packages.memory.retrieval.bm25 import BM25Document, BM25Index
from packages.memory.retrieval.rerank import LexicalOverlapReranker
from packages.memory.retrieval.retriever import HybridRetriever
from packages.memory.store.base import VectorRecord
from packages.memory.store.fake import FakeVectorStore


async def test_hybrid_retriever_combines_dense_and_bm25_with_isolation() -> None:
    embedder = FakeEmbeddingProvider(dimensions=8)
    store = FakeVectorStore()
    bm25 = BM25Index()
    metrics = MemoryMetrics()

    vecs = await embedder.embed(["Bangkok office policy", "Other user secret"])
    await store.upsert(
        [
            VectorRecord(
                id="c1",
                owner_id="u1",
                scope=MemoryScope.user,
                source_id="doc-1",
                text="Bangkok office policy",
                embedding=vecs[0],
                metadata={"title": "Office", "page": 1},
            ),
            VectorRecord(
                id="c2",
                owner_id="u2",
                scope=MemoryScope.user,
                source_id="doc-2",
                text="Other user secret",
                embedding=vecs[1],
            ),
        ]
    )
    bm25.add(
        [
            BM25Document(
                id="c1",
                owner_id="u1",
                scope=MemoryScope.user,
                source_id="doc-1",
                text="Bangkok office policy",
                metadata={"title": "Office", "page": 1},
            ),
            BM25Document(
                id="c2",
                owner_id="u2",
                scope=MemoryScope.user,
                source_id="doc-2",
                text="Other user secret",
            ),
        ]
    )

    retriever = HybridRetriever(
        embedder=embedder,
        store=store,
        bm25=bm25,
        reranker=LexicalOverlapReranker(),
        metrics=metrics,
    )
    results = await retriever.retrieve(
        owner_id="u1", query=MemoryQuery(text="Bangkok office", k=5)
    )
    assert len(results) == 1
    assert results[0].citation.source_id == "doc-1"
    assert results[0].citation.page == 1
    assert metrics.retrieval_queries == 1
    assert metrics.hit_rate == 1.0
