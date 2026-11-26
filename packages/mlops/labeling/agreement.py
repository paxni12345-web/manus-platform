"""Inter-annotator agreement metrics (observed agreement & Cohen's kappa)."""

from __future__ import annotations

from collections import Counter


def observed_agreement(
    labels_a: tuple[str, ...],
    labels_b: tuple[str, ...],
) -> float:
    """Compute raw fraction of items where two annotators assigned the same label."""
    if len(labels_a) != len(labels_b):
        raise ValueError("Annotator label sequences must have equal length")
    if not labels_a:
        return 0.0
    matches = sum(1 for a, b in zip(labels_a, labels_b, strict=True) if a == b)
    return matches / len(labels_a)


def cohens_kappa(
    labels_a: tuple[str, ...],
    labels_b: tuple[str, ...],
) -> float:
    """Compute Cohen's kappa coefficient for two categorical label sequences."""
    if len(labels_a) != len(labels_b):
        raise ValueError("Annotator label sequences must have equal length")
    n = len(labels_a)
    if n == 0:
        return 0.0

    p_o = observed_agreement(labels_a, labels_b)
    counts_a = Counter(labels_a)
    counts_b = Counter(labels_b)
    categories = set(counts_a.keys()) | set(counts_b.keys())
    p_e = sum((counts_a[c] / n) * (counts_b[c] / n) for c in categories)
    if p_e >= 1.0:
        return 1.0 if p_o == 1.0 else 0.0
    return (p_o - p_e) / (1.0 - p_e)
