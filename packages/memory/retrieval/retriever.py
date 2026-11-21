"""Hybrid dense + BM25 retriever with RRF fusion, reranking, and MMR diversity.

Callers: MemoryService and unit tests.
Constraints: Enforces owner_id isolation, clamps k <= 20, records metrics.
"""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Any

from packages.contracts.common import JsonDict
from packages.contracts.memory import MemoryQuery, MemoryScope, RetrievedChunk
from packages.memory.embeddings.base import EmbeddingProvider
from packages.memory.metrics import MemoryMetrics
from packages.memory.retrieval.bm25 import BM25Index
from packages.memory.retrieval.citations import build_citation
from packages.memory.retrieval.mmr import select_mmr
from packages.memory.retrieval.query_rewrite import rewrite_queries
from packages.memory.retrieval.rerank import Reranker
from packages.memory.store.base import VectorStore


class HybridRetriever:
    """Combines dense VectorStore and BM25Index via Reciprocal Rank Fusion."""

    def __init__(
        self,
        *,
        embedder: EmbeddingProvider,
        store: VectorStore,
        bm25: BM25Index,
        reranker: Reranker | None = None,
        metrics: MemoryMetrics | None = None,
        rrf_k: int = 60,
    ) -> None:
        self._embedder = embedder
        self._store = store
        self._bm25 = bm25
        self._reranker = reranker
        self._metrics = metrics
        self._rrf_k = max(1, rrf_k)

    async def retrieve(
        self,
        *,
        owner_id: str,
        query: MemoryQuery,
        scope: MemoryScope | None = None,
    ) -> list[RetrievedChunk]:
        """Run hybrid dense + BM25 search strictly scoped to owner_id."""
        start = time.perf_counter()
        target_scope = scope if scope is not None else query.scope
        variants = rewrite_queries(query.text, max_variants=2)
        if not variants:
            return []

        pool_k = min(40, query.k * 3)
        rrf_scores: dict[str, float] = defaultdict(float)
        payloads: dict[str, tuple[str, str, JsonDict]] = {}

        embeddings = await self._embedder.embed(variants)
        for q_text, q_vec in zip(variants, embeddings, strict=True):
            dense_hits = await self._store.search(
                owner_id=owner_id,
                scope=target_scope,
                query_embedding=q_vec,
                k=pool_k,
                filters=query.filters,
            )
            for rank, d_hit in enumerate(dense_hits, start=1):
                rec = d_hit.record
                rrf_scores[rec.id] += 1.0 / (self._rrf_k + rank)
                payloads.setdefault(rec.id, (rec.source_id, rec.text, rec.metadata))

            bm25_hits = self._bm25.search(
                owner_id=owner_id,
                scope=target_scope,
                query=q_text,
                k=pool_k,
            )
            for rank, b_hit in enumerate(bm25_hits, start=1):
                doc = b_hit.document
                rrf_scores[doc.id] += 1.0 / (self._rrf_k + rank)
                payloads.setdefault(doc.id, (doc.source_id, doc.text, doc.metadata))

        candidates: list[RetrievedChunk] = []
        for cid, score in sorted(
            rrf_scores.items(), key=lambda kv: kv[1], reverse=True
        ):
            source_id, text, meta = payloads[cid]
            if not _matches_filters(meta, query.filters):
                continue
            candidates.append(
                RetrievedChunk(
                    text=text,
                    score=round(score, 6),
                    citation=build_citation(
                        source_id=source_id, text=text, metadata=meta
                    ),
                )
            )

        if self._reranker is not None and candidates:
            candidates = await self._reranker.rerank(
                query.text, candidates, top_k=pool_k
            )

        selected = select_mmr(candidates, k=query.k)
        if self._metrics is not None:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self._metrics.record_retrieval(hits=len(selected), elapsed_ms=elapsed_ms)
        return selected


def _matches_filters(meta: JsonDict, filters: dict[str, Any]) -> bool:
    if not filters:
        return True
    return all(meta.get(k) == v for k, v in filters.items())


__all__ = ["HybridRetriever"]
