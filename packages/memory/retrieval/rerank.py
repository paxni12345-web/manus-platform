"""Optional result reranker protocol and lexical-overlap reranker.

Callers: HybridRetriever and unit tests.
Constraints: Preserves all metadata and bounds scores to >= 0.0.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from packages.contracts.memory import RetrievedChunk
from packages.memory.retrieval.bm25 import tokenize_text


@runtime_checkable
class Reranker(Protocol):
    """Port for rescoring candidate RetrievedChunk items against a query."""

    async def rerank(
        self, query: str, chunks: list[RetrievedChunk], *, top_k: int = 5
    ) -> list[RetrievedChunk]:
        """Return top_k chunks ordered by relevance to query."""


class LexicalOverlapReranker:
    """Fast zero-dependency reranker blending RRF score with token overlap."""

    async def rerank(
        self, query: str, chunks: list[RetrievedChunk], *, top_k: int = 5
    ) -> list[RetrievedChunk]:
        if not chunks:
            return []
        q_tokens = set(tokenize_text(query))
        rescored: list[RetrievedChunk] = []
        for ch in chunks:
            c_tokens = set(tokenize_text(ch.text))
            overlap = len(q_tokens & c_tokens) / len(q_tokens) if q_tokens else 0.0
            blended = round((0.6 * ch.score) + (0.4 * overlap), 6)
            rescored.append(ch.model_copy(update={"score": blended}))
        rescored.sort(key=lambda item: item.score, reverse=True)
        return rescored[: max(1, top_k)]


__all__ = ["LexicalOverlapReranker", "Reranker"]
