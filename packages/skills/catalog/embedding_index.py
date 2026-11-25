"""Bilingual (Thai + English) character n-gram embedding index for skill matching.

Callers: Skill router/matcher and unit tests.
Constraints: Pure Python, zero external model downloads; <= 300 LOC.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence

from packages.skills.catalog.index_builder import SkillIndexEntry

_TOKEN_RE = re.compile(r"[a-z0-9\u0E00-\u0E7F]+", re.IGNORECASE)
_EMBED_DIM = 128


def _extract_features(text: str) -> list[str]:
    low = text.lower().strip()
    features = _TOKEN_RE.findall(low)
    # Add character 3-grams for Thai (no spaces) and fuzzy English matching
    compact = re.sub(r"\s+", "", low)
    for i in range(max(0, len(compact) - 2)):
        features.append(compact[i : i + 3])
    return features


def embed_text(text: str, *, dim: int = _EMBED_DIM) -> list[float]:
    """Compute a deterministic L2-normalized feature-hashing vector."""
    vec = [0.0] * dim
    for feat in _extract_features(text):
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=4).digest()
        idx = int.from_bytes(digest, "little") % dim
        vec[idx] += 1.0
    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0.0:
        vec = [x / norm for x in vec]
    return vec


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    return sum(x * y for x, y in zip(a, b, strict=True))


class SkillEmbeddingIndex:
    """In-memory semantic index over skill descriptions and triggers."""

    def __init__(self, *, dim: int = _EMBED_DIM) -> None:
        self._dim = dim
        self._vectors: dict[str, list[float]] = {}

    def add(self, name: str, text: str) -> None:
        """Index a skill by its searchable text."""
        self._vectors[name] = embed_text(text, dim=self._dim)

    def build(self, entries: Sequence[SkillIndexEntry]) -> None:
        """Populate the index from SkillIndexEntry records."""
        for entry in entries:
            combined = f"{entry.name} {entry.description} {' '.join(entry.triggers)}"
            self.add(entry.name, combined)

    def search(self, query: str, *, top_k: int = 5) -> list[tuple[str, float]]:
        """Return top_k (skill_name, score) pairs sorted by descending similarity."""
        if not query.strip() or not self._vectors:
            return []
        q_vec = embed_text(query, dim=self._dim)
        scored = [
            (name, cosine_similarity(q_vec, vec)) for name, vec in self._vectors.items()
        ]
        scored.sort(key=lambda pair: (-pair[1], pair[0]))
        return scored[:top_k]


__all__ = ["SkillEmbeddingIndex", "cosine_similarity", "embed_text"]
