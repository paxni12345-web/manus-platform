"""Eval-set decontamination to prevent benchmark leakage into training data."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass

_WS_RE = re.compile(r"\s+")


def _norm(text: str) -> str:
    return _WS_RE.sub(" ", text.strip().lower())


def _ngram_set(text: str, n: int = 8) -> set[str]:
    tokens = _norm(text).split(" ")
    if len(tokens) < n:
        return {" ".join(tokens)} if tokens and tokens[0] else set()
    return {" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


@dataclass(frozen=True, slots=True)
class DecontaminationReport[T]:
    """Cleaned training items and count of removed eval-overlapping items."""

    clean_items: tuple[T, ...]
    removed_count: int


class Decontaminator:
    """Removes training examples that overlap with evaluation benchmarks."""

    def __init__(self, *, ngram_size: int = 8) -> None:
        self._ngram_size = max(1, ngram_size)

    def decontaminate[T](
        self,
        train_items: tuple[T, ...],
        eval_texts: tuple[str, ...],
        *,
        text_fn: Callable[[T], str],
    ) -> DecontaminationReport[T]:
        """Filter out any train item sharing exact hash or n-gram with eval_texts."""
        eval_hashes = {
            hashlib.sha256(_norm(t).encode("utf-8")).hexdigest() for t in eval_texts
        }
        eval_ngrams: set[str] = set()
        for t in eval_texts:
            eval_ngrams.update(_ngram_set(t, self._ngram_size))

        clean: list[T] = []
        removed = 0
        for item in train_items:
            text = _norm(text_fn(item))
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            if digest in eval_hashes:
                removed += 1
                continue
            item_ngrams = _ngram_set(text, self._ngram_size)
            if item_ngrams & eval_ngrams:
                removed += 1
                continue
            clean.append(item)

        return DecontaminationReport(clean_items=tuple(clean), removed_count=removed)
