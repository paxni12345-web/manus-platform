"""Hallucination guard: detect numbers and URLs absent from tool outputs.

Callers: agent_core/quality/self_check.py.
Constraints: Compares response numbers/URLs against observed tool output strings.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

_URL_RE = re.compile(r"https?://[^\s\)\]>\"']+")
_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?")


@dataclass(slots=True)
class HallucinationReport:
    """Detected numbers or URLs in response text not grounded in tool outputs."""

    ok: bool
    ungrounded_numbers: list[str] = field(default_factory=list)
    ungrounded_urls: list[str] = field(default_factory=list)


def detect_ungrounded_entities(
    response_text: str,
    tool_outputs: Sequence[str],
    *,
    ignore_small_ints: bool = True,
) -> HallucinationReport:
    """Return ungrounded numbers and URLs not present in tool_outputs."""
    corpus = "\n".join(tool_outputs)
    corpus_urls = {u.rstrip(".,;") for u in _URL_RE.findall(corpus)}
    corpus_nums = set(_NUMBER_RE.findall(corpus))

    bad_urls: list[str] = []
    for u in _URL_RE.findall(response_text):
        cleaned = u.rstrip(".,;")
        if cleaned not in corpus_urls and cleaned not in bad_urls:
            bad_urls.append(cleaned)

    bad_nums: list[str] = []
    for num in _NUMBER_RE.findall(response_text):
        if ignore_small_ints and num.isdigit() and int(num) <= 10:
            continue
        if num not in corpus_nums and num not in bad_nums:
            bad_nums.append(num)

    return HallucinationReport(
        ok=(len(bad_urls) == 0 and len(bad_nums) == 0),
        ungrounded_numbers=bad_nums,
        ungrounded_urls=bad_urls,
    )
