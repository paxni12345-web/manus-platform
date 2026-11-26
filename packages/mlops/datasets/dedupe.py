"""Pure-Python exact + MinHash near-duplicate removal for text datasets."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass

_WS_RE = re.compile(r"\s+")


def _normalize(text: str) -> str:
    return _WS_RE.sub(" ", text.strip().lower())


def _shingles(text: str, k: int = 3) -> set[str]:
    norm = _normalize(text)
    if len(norm) <= k:
        return {norm} if norm else set()
    return {norm[i : i + k] for i in range(len(norm) - k + 1)}


def _minhash_signature(shingles: set[str], num_perm: int = 64) -> tuple[int, ...]:
    if not shingles:
        return (0,) * num_perm
    sig: list[int] = []
    for seed in range(num_perm):
        best = (1 << 64) - 1
        prefix = f"{seed}:".encode("ascii")
        for sh in shingles:
            digest = hashlib.blake2b(
                prefix + sh.encode("utf-8"), digest_size=8
            ).digest()
            val = int.from_bytes(digest, "big")
            if val < best:
                best = val
        sig.append(best)
    return tuple(sig)


def _jaccard_sig(a: tuple[int, ...], b: tuple[int, ...]) -> float:
    matches = sum(1 for x, y in zip(a, b, strict=True) if x == y)
    return matches / len(a)


@dataclass(frozen=True, slots=True)
class DedupeResult[T]:
    """Deduplicated items and count of removed exact/near duplicates."""

    items: tuple[T, ...]
    exact_removed: int
    near_removed: int


class ExactAndMinHashDeduplicator:
    """Removes exact duplicates by SHA-256 and near-duplicates via MinHash."""

    def __init__(
        self,
        *,
        similarity_threshold: float = 0.85,
        num_perm: int = 64,
        shingle_size: int = 3,
    ) -> None:
        if not (0.0 < similarity_threshold <= 1.0):
            raise ValueError("similarity_threshold must be in (0, 1]")
        self._threshold = similarity_threshold
        self._num_perm = num_perm
        self._shingle_size = shingle_size

    def deduplicate[T](
        self,
        items: tuple[T, ...],
        *,
        text_fn: Callable[[T], str],
    ) -> DedupeResult[T]:
        """Keep first occurrence of each exact and MinHash-similar item."""
        seen_hashes: set[str] = set()
        kept_sigs: list[tuple[int, ...]] = []
        kept: list[T] = []
        exact_removed = 0
        near_removed = 0

        for item in items:
            norm = _normalize(text_fn(item))
            exact_hash = hashlib.sha256(norm.encode("utf-8")).hexdigest()
            if exact_hash in seen_hashes:
                exact_removed += 1
                continue

            sig = _minhash_signature(
                _shingles(norm, k=self._shingle_size), num_perm=self._num_perm
            )
            is_near = any(
                _jaccard_sig(sig, existing) >= self._threshold for existing in kept_sigs
            )
            if is_near:
                near_removed += 1
                continue

            seen_hashes.add(exact_hash)
            kept_sigs.append(sig)
            kept.append(item)

        return DedupeResult(
            items=tuple(kept),
            exact_removed=exact_removed,
            near_removed=near_removed,
        )
