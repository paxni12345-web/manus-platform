"""Thai-aware BM25 keyword search index with strict owner/scope isolation.

Callers: HybridRetriever, MemoryService, and unit tests.
Constraints: Tokenizes Latin words and Thai character 3-grams for zero-dep recall.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Final

from pydantic import BaseModel, Field

from packages.contracts.common import JsonDict
from packages.contracts.memory import MemoryScope

_WORD_RE: Final[re.Pattern[str]] = re.compile(r"[a-zA-Z0-9_]+|[\u0e00-\u0e7f]+")
_THAI_RE: Final[re.Pattern[str]] = re.compile(r"^[\u0e00-\u0e7f]+$")


def tokenize_text(text: str) -> list[str]:
    """Tokenize English/numeric words and Thai text into searchable terms."""
    tokens: list[str] = []
    for raw in _WORD_RE.findall(text.lower()):
        if _THAI_RE.fullmatch(raw) and len(raw) > 3:
            tokens.append(raw)
            tokens.extend(raw[i : i + 3] for i in range(len(raw) - 2))
        else:
            tokens.append(raw)
    return tokens


class BM25Document(BaseModel):
    """Indexed document chunk for BM25 keyword scoring."""

    id: str = Field(min_length=1)
    owner_id: str = Field(min_length=1)
    scope: MemoryScope
    source_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    metadata: JsonDict = Field(default_factory=dict)


class BM25Hit(BaseModel):
    """Ranked BM25 keyword search result."""

    document: BM25Document
    score: float


class BM25Index:
    """In-memory Okapi BM25 index with owner_id and scope isolation."""

    def __init__(self, *, k1: float = 1.5, b: float = 0.75) -> None:
        self._k1 = k1
        self._b = b
        self._docs: dict[str, BM25Document] = {}
        self._tf: dict[str, Counter[str]] = {}

    def add(self, docs: list[BM25Document]) -> int:
        for doc in docs:
            self._docs[doc.id] = doc
            self._tf[doc.id] = Counter(tokenize_text(doc.text))
        return len(docs)

    def delete_by_source(self, *, owner_id: str, source_id: str) -> int:
        to_del = [
            did
            for did, d in self._docs.items()
            if d.owner_id == owner_id and d.source_id == source_id
        ]
        for did in to_del:
            del self._docs[did]
            del self._tf[did]
        return len(to_del)

    def delete_by_owner(self, *, owner_id: str) -> int:
        to_del = [did for did, d in self._docs.items() if d.owner_id == owner_id]
        for did in to_del:
            del self._docs[did]
            del self._tf[did]
        return len(to_del)

    def search(
        self,
        *,
        owner_id: str,
        scope: MemoryScope | None,
        query: str,
        k: int = 5,
    ) -> list[BM25Hit]:
        q_terms = tokenize_text(query)
        if not q_terms:
            return []
        pool = [
            d
            for d in self._docs.values()
            if d.owner_id == owner_id and (scope is None or d.scope == scope)
        ]
        if not pool:
            return []

        n_docs = len(pool)
        avg_len = sum(sum(self._tf[d.id].values()) for d in pool) / n_docs or 1.0
        df: Counter[str] = Counter()
        for term in set(q_terms):
            df[term] = sum(1 for d in pool if self._tf[d.id][term] > 0)

        hits: list[BM25Hit] = []
        for doc in pool:
            tf_map = self._tf[doc.id]
            doc_len = sum(tf_map.values()) or 1
            score = 0.0
            for term in q_terms:
                freq = tf_map[term]
                if freq == 0:
                    continue
                idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
                denom = freq + self._k1 * (
                    1.0 - self._b + self._b * (doc_len / avg_len)
                )
                score += idf * ((freq * (self._k1 + 1.0)) / denom)
            if score > 0.0:
                hits.append(BM25Hit(document=doc, score=score))

        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[: max(1, k)]


__all__ = ["BM25Document", "BM25Hit", "BM25Index", "tokenize_text"]
