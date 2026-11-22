"""Resilient element resolution independent of volatile CSS class names.

Callers: browser_ext2 retry_strategies, site_memory, pattern handlers.
Constraints: ADR-003 compliant; no Playwright dependency.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from packages.sandbox.toolserver.browser_ext2.perception_fusion import (
    ElementNode,
    FusedPage,
)

_TOKEN_RE = re.compile(r"[a-z0-9\u0E00-\u0E7F]+", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ElementQuery:
    """Semantic query describing a target element without relying on CSS classes."""

    description: str = ""
    role: str = ""
    label: str = ""
    near_text: str = ""
    prefer_interactive: bool = True


@dataclass(frozen=True, slots=True)
class ResolvedCandidate:
    """Scored element match with explanation of matched signals."""

    element: ElementNode
    score: float
    matched_by: tuple[str, ...]


def _tokens(text: str) -> set[str]:
    return {m.group(0).lower() for m in _TOKEN_RE.finditer(text)}


def _token_overlap(a: str, b: str) -> float:
    ta = _tokens(a)
    tb = _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _score_element(
    node: ElementNode,
    query: ElementQuery,
    page: FusedPage,
    index: int,
) -> ResolvedCandidate | None:
    if not node.visible:
        return None
    score = 0.0
    reasons: list[str] = []

    target_label = query.label.strip().lower()
    node_label = node.label.strip().lower()
    node_text = node.text.strip().lower()

    if target_label:
        if node_label == target_label or node_text == target_label:
            score += 0.55
            reasons.append("exact_label")
        else:
            ov = max(
                _token_overlap(target_label, node_label),
                _token_overlap(target_label, node_text),
            )
            if ov > 0:
                score += 0.4 * ov
                reasons.append("fuzzy_label")

    if query.description:
        desc_ov = max(
            _token_overlap(query.description, node.label),
            _token_overlap(query.description, node.text),
            _token_overlap(query.description, node.attrs.get("name", "")),
            _token_overlap(query.description, node.attrs.get("aria-label", "")),
        )
        if desc_ov > 0:
            score += 0.35 * desc_ov
            reasons.append("description")

    if query.role:
        if node.role == query.role.strip().lower():
            score += 0.25
            reasons.append("role")
        else:
            score -= 0.1

    if query.near_text:
        start = max(0, index - 3)
        end = min(len(page.elements), index + 4)
        window_text = " ".join(
            f"{el.label} {el.text}" for el in page.elements[start:end]
        )
        near_ov = _token_overlap(query.near_text, window_text)
        if near_ov > 0:
            score += 0.2 * near_ov
            reasons.append("near_text")

    if query.prefer_interactive and node.interactive:
        score += 0.05
        reasons.append("interactive")

    if score <= 0.0:
        return None
    return ResolvedCandidate(
        element=node,
        score=round(min(score, 1.0), 4),
        matched_by=tuple(reasons),
    )


def resolve_element(
    page: FusedPage,
    query: ElementQuery,
    *,
    min_score: float = 0.2,
    limit: int = 5,
) -> list[ResolvedCandidate]:
    """Return ranked candidate elements matching the semantic query."""
    candidates: list[ResolvedCandidate] = []
    for idx, node in enumerate(page.elements):
        cand = _score_element(node, query, page, idx)
        if cand is not None and cand.score >= min_score:
            candidates.append(cand)
    candidates.sort(key=lambda c: (-c.score, len(c.element.dom_path)))
    return candidates[:limit]
