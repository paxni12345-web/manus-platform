"""Document fingerprinting via hashed k-shingles to detect partial copying."""

from __future__ import annotations

import re
from hashlib import sha256

from packages.enterprise.dlp.classifiers import ClassifierMatch, make_match

_WORD_RE = re.compile(r"\w+", re.UNICODE)


def _extract_shingles(text: str, shingle_size: int) -> list[tuple[str, int, int]]:
    tokens = [(m.group(0).lower(), m.start(), m.end()) for m in _WORD_RE.finditer(text)]
    if len(tokens) < shingle_size:
        return []
    shingles: list[tuple[str, int, int]] = []
    for i in range(len(tokens) - shingle_size + 1):
        window = tokens[i : i + shingle_size]
        phrase = " ".join(tok for tok, _, _ in window)
        digest = sha256(phrase.encode("utf-8")).hexdigest()[:16]
        shingles.append((digest, window[0][1], window[-1][2]))
    return shingles


class DocumentFingerprintClassifier:
    """Detects partial copies of registered confidential documents using shingles."""

    def __init__(
        self,
        shingle_size: int = 5,
        min_matching_shingles: int = 3,
        min_overlap_ratio: float = 0.15,
    ) -> None:
        self._shingle_size = shingle_size
        self._min_matching = min_matching_shingles
        self._min_ratio = min_overlap_ratio
        self._registered: dict[str, set[str]] = {}

    def register_document(self, doc_id: str, content: str) -> int:
        """Index hashed shingles of a confidential document; never stores raw text."""
        shingles = {h for h, _, _ in _extract_shingles(content, self._shingle_size)}
        self._registered[doc_id] = shingles
        return len(shingles)

    def classify(self, text: str) -> list[ClassifierMatch]:
        """Detect if text contains a partial copy of any registered document."""
        candidate = _extract_shingles(text, self._shingle_size)
        if not candidate:
            return []
        candidate_hashes = {h for h, _, _ in candidate}
        matches: list[ClassifierMatch] = []

        for doc_id, doc_shingles in self._registered.items():
            if not doc_shingles:
                continue
            overlap = candidate_hashes & doc_shingles
            ratio = len(overlap) / len(doc_shingles)
            if len(overlap) >= self._min_matching or ratio >= self._min_ratio:
                matched_spans = [
                    (start, end) for h, start, end in candidate if h in overlap
                ]
                start_off = min(s for s, _ in matched_spans)
                end_off = max(e for _, e in matched_spans)
                matches.append(
                    make_match(
                        f"doc_fingerprint:{doc_id}",
                        text,
                        start_off,
                        end_off,
                        severity="high",
                        confidence=min(1.0, ratio + 0.3),
                    )
                )
        return matches


__all__ = ["DocumentFingerprintClassifier"]
