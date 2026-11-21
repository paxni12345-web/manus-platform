"""Maximal Marginal Relevance (MMR) diversity deduplication.

Callers: HybridRetriever and unit tests.
Constraints: Balances relevance score and inter-chunk lexical diversity.
"""

from __future__ import annotations

from packages.contracts.memory import RetrievedChunk
from packages.memory.retrieval.bm25 import tokenize_text


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def select_mmr(
    candidates: list[RetrievedChunk],
    *,
    k: int = 5,
    lambda_mult: float = 0.7,
) -> list[RetrievedChunk]:
    """Select up to k diverse, relevant chunks using Maximal Marginal Relevance."""
    if not candidates or k <= 0:
        return []
    remaining = list(candidates)
    token_sets = [set(tokenize_text(c.text)) for c in remaining]
    selected: list[RetrievedChunk] = []
    selected_tokens: list[set[str]] = []

    while remaining and len(selected) < k:
        best_idx = 0
        best_val = float("-inf")
        for idx, cand in enumerate(remaining):
            redundancy = (
                max(_jaccard(token_sets[idx], st) for st in selected_tokens)
                if selected_tokens
                else 0.0
            )
            mmr_score = (lambda_mult * cand.score) - ((1.0 - lambda_mult) * redundancy)
            if mmr_score > best_val:
                best_val = mmr_score
                best_idx = idx
        selected.append(remaining.pop(best_idx))
        selected_tokens.append(token_sets.pop(best_idx))

    return selected


__all__ = ["select_mmr"]
