"""Pagination Next pattern handler: detect and click Next page controls."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_NEXT_TEXT_RE = re.compile(
    r"^(?:next(?:\s+page)?|ถัดไป|›|»|>)$",
    re.IGNORECASE,
)


def _selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id.strip():
        return f"#{tag_id.strip()}"
    rel = tag.get("rel")
    if isinstance(rel, list) and "next" in rel:
        return f'{tag.name}[rel="next"]'
    classes = tag.get("class")
    if isinstance(classes, list) and classes:
        return f"{tag.name}.{'.'.join(str(c) for c in classes[:2] if c)}"
    return tag.name


def _is_disabled(tag: Tag) -> bool:
    if tag.has_attr("disabled"):
        return True
    if str(tag.get("aria-disabled", "")).lower() == "true":
        return True
    classes = [str(c).lower() for c in (tag.get("class") or [])]
    return "disabled" in classes


def _find_next_control(soup: BeautifulSoup) -> Tag | None:
    for tag in soup.find_all(["a", "button"]):
        rel = tag.get("rel")
        if isinstance(rel, list) and "next" in [str(r).lower() for r in rel]:
            return tag
        if isinstance(rel, str) and rel.lower() == "next":
            return tag
        aria = str(tag.get("aria-label", "")).strip()
        text = " ".join(tag.get_text(" ", strip=True).split())
        if _NEXT_TEXT_RE.match(aria) or _NEXT_TEXT_RE.match(text):
            return tag
    return None


class PaginationNextHandler:
    """Handle Next-button / rel=next pagination controls."""

    pattern_id: str = "pagination_next"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a Next pagination control is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return _find_next_control(soup) is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit a click action for the Next control unless already at last page."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        ctrl = _find_next_control(soup)
        if ctrl is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        label = " ".join(ctrl.get_text(" ", strip=True).split()) or str(
            ctrl.get("aria-label", "Next")
        )
        href = str(ctrl.get("href", ""))

        if _is_disabled(ctrl):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=True,
                actions=(),
                extracted={"at_last_page": True, "next_href": href},
                attempts=min(1, max_attempts),
            )

        action = PatternAction(
            kind="click",
            selector=_selector(ctrl),
            value=href or label,
            note="Navigate to next page",
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(action,),
            extracted={"at_last_page": False, "next_href": href, "label": label},
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that URL, page text, or next-link target changed after clicking."""
        if after.url != before.url:
            return True
        b_ctrl = _find_next_control(BeautifulSoup(before.html, "html.parser"))
        a_ctrl = _find_next_control(BeautifulSoup(after.html, "html.parser"))
        b_href = str(b_ctrl.get("href", "")) if b_ctrl else ""
        a_href = str(a_ctrl.get("href", "")) if a_ctrl else ""
        if b_href != a_href:
            return True
        return after.text != before.text


HANDLER = PaginationNextHandler()

__all__ = ["PaginationNextHandler", "HANDLER"]
