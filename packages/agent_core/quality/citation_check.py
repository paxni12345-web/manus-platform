"""Verify report factual claims reference recorded findings URLs.

Callers: agent_core/quality/self_check.py.
Constraints: Flags uncited factual sentences and URLs absent from recorded findings.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

_URL_RE = re.compile(r"https?://[^\s\)\]>\"']+")
_CITATION_REF_RE = re.compile(r"\[\d+\]|https?://[^\s\)\]>\"']+")
_FACT_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?%|\$\d+|\b\d{4}\b")


@dataclass(slots=True)
class CitationCheckResult:
    """Result of checking report text against recorded finding URLs."""

    ok: bool
    uncited_claims: list[str] = field(default_factory=list)
    unknown_urls: list[str] = field(default_factory=list)


def check_citations(
    report_text: str,
    recorded_urls: Sequence[str],
) -> CitationCheckResult:
    """Check that numeric/factual sentences cite sources and URLs are recorded."""
    known = {u.strip().rstrip(".,;") for u in recorded_urls if u.strip()}
    unknown_urls: list[str] = []
    for raw_url in _URL_RE.findall(report_text):
        cleaned = raw_url.rstrip(".,;")
        if cleaned not in known and cleaned not in unknown_urls:
            unknown_urls.append(cleaned)

    uncited: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", report_text):
        s = sentence.strip()
        if not s:
            continue
        if _FACT_NUMBER_RE.search(s) and not _CITATION_REF_RE.search(s):
            uncited.append(s)

    return CitationCheckResult(
        ok=(len(uncited) == 0 and len(unknown_urls) == 0),
        uncited_claims=uncited,
        unknown_urls=unknown_urls,
    )
