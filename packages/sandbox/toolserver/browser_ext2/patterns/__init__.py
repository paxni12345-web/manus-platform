"""Shared types, protocol, and HTML snapshot parser for Ext2 browser patterns.

Callers: packages/sandbox/toolserver/browser_ext2/patterns/*/handler.py and tests.
Constraints: ADR-003 compliant (no db/secrets); no Playwright runtime dependency.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any, Protocol, runtime_checkable

_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class PatternAction:
    """Single declarative browser action emitted by a pattern handler."""

    kind: str
    selector: str = ""
    value: str = ""
    note: str = ""


@dataclass(frozen=True, slots=True)
class PatternResult:
    """Outcome of running a PatternHandler on a PageSnapshot."""

    pattern_id: str
    detected: bool
    succeeded: bool
    requires_handoff: bool = False
    handoff_reason: str = ""
    actions: tuple[PatternAction, ...] = ()
    extracted: dict[str, Any] = field(default_factory=dict)
    attempts: int = 1


@dataclass(frozen=True, slots=True)
class PageSnapshot:
    """Normalized offline representation of a rendered DOM snapshot."""

    url: str
    html: str
    title: str = ""
    text: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class PatternHandler(Protocol):
    """Contract implemented by all 40 browser pattern handlers."""

    pattern_id: str

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if this pattern is present on the page snapshot."""
        ...

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Produce safe bounded actions or a human handoff signal."""
        ...

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify whether applying the handler produced the expected state change."""
        ...


class _SnapshotTextParser(HTMLParser):
    """Minimal stdlib HTML parser extracting title, visible text, and tag counts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._in_title = False
        self._skip_depth = 0
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.tags: dict[str, int] = {}
        self.ids: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        self.tags[tag_lower] = self.tags.get(tag_lower, 0) + 1
        if tag_lower in {"script", "style", "noscript"}:
            self._skip_depth += 1
        elif tag_lower == "title":
            self._in_title = True
        for name, val in attrs:
            if name == "id" and val:
                self.ids.append(val)

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag_lower == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        stripped = data.strip()
        if not stripped:
            return
        if self._in_title:
            self.title_parts.append(stripped)
        if self._skip_depth == 0:
            self.text_parts.append(stripped)


def snapshot_from_html(
    raw_html: str,
    *,
    url: str = "http://127.0.0.1/fixture",
    metadata: dict[str, Any] | None = None,
) -> PageSnapshot:
    """Parse raw HTML into a normalized PageSnapshot using stdlib HTMLParser."""
    parser = _SnapshotTextParser()
    parser.feed(raw_html)
    parser.close()
    title = _WHITESPACE_RE.sub(" ", html.unescape(" ".join(parser.title_parts))).strip()
    text = _WHITESPACE_RE.sub(" ", html.unescape(" ".join(parser.text_parts))).strip()
    merged_meta: dict[str, Any] = {
        "tag_counts": parser.tags,
        "element_ids": tuple(parser.ids),
    }
    if metadata:
        merged_meta.update(metadata)
    return PageSnapshot(
        url=url,
        html=raw_html,
        title=title,
        text=text,
        metadata=merged_meta,
    )


__all__ = [
    "PageSnapshot",
    "PatternAction",
    "PatternHandler",
    "PatternResult",
    "snapshot_from_html",
]
