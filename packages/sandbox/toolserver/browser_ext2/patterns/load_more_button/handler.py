"""Load-more button pattern handler: detect and click incremental load controls."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_LOAD_MORE_RE = re.compile(
    r"^(?:load\s+more|show\s+more|view\s+more|more\s+results|"
    r"โหลดเพิ่ม|ดูเพิ่มเติม)(?:\s+\(\d+\))?$",
    re.IGNORECASE,
)


def _selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id.strip():
        return f"#{tag_id.strip()}"
    classes = tag.get("class")
    if isinstance(classes, list) and classes:
        return f"{tag.name}.{'.'.join(str(c) for c in classes[:2] if c)}"
    return tag.name


def _is_disabled(tag: Tag) -> bool:
    if tag.has_attr("disabled") or tag.has_attr("hidden"):
        return True
    if str(tag.get("aria-disabled", "")).lower() == "true":
        return True
    classes = [str(c).lower() for c in (tag.get("class") or [])]
    return "disabled" in classes or "hidden" in classes


def _find_load_more(soup: BeautifulSoup) -> Tag | None:
    for tag in soup.find_all(["button", "a", "input"]):
        if tag.name == "a" and str(tag.get("role", "")).lower() != "button":
            classes = " ".join(str(c).lower() for c in (tag.get("class") or []))
            if "load-more" not in classes:
                continue
        label = " ".join(tag.get_text(" ", strip=True).split())
        if not label and tag.name == "input":
            label = str(tag.get("value", "")).strip()
        aria = str(tag.get("aria-label", "")).strip()
        if _LOAD_MORE_RE.match(label) or _LOAD_MORE_RE.match(aria):
            return tag
    return None


def _count_items(soup: BeautifulSoup) -> int:
    items = soup.select("[data-item-id], .result-item, .card, li.item")
    if items:
        return len(items)
    return len(soup.find_all("li"))


class LoadMoreButtonHandler:
    """Detect and click 'Load more' / 'Show more' buttons."""

    pattern_id: str = "load_more_button"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a Load More control is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return _find_load_more(soup) is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit a click action on the Load More button unless exhausted/disabled."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        btn = _find_load_more(soup)
        if btn is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        count = _count_items(soup)
        label = " ".join(btn.get_text(" ", strip=True).split()) or str(
            btn.get("value", "Load more")
        )
        if _is_disabled(btn):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=True,
                actions=(),
                extracted={"exhausted": True, "item_count": count, "label": label},
                attempts=min(1, max_attempts),
            )

        action = PatternAction(
            kind="click",
            selector=_selector(btn),
            value=label,
            note="Click load more button to append items",
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(action,),
            extracted={"exhausted": False, "item_count": count, "label": label},
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that more items loaded or the load-more button is gone/disabled."""
        b_soup = BeautifulSoup(before.html, "html.parser")
        a_soup = BeautifulSoup(after.html, "html.parser")
        if _count_items(a_soup) > _count_items(b_soup):
            return True
        a_btn = _find_load_more(a_soup)
        return a_btn is None or _is_disabled(a_btn)


HANDLER = LoadMoreButtonHandler()

__all__ = ["LoadMoreButtonHandler", "HANDLER"]
