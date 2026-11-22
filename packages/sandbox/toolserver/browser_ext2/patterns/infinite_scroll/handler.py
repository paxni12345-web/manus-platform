"""Infinite scroll pattern handler: detect scroll feeds and emit bounded scrolls."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_CONTAINER_HINT_RE = re.compile(
    r"(infinite[-_]?scroll|feed[-_]?list|scroll[-_]?container)",
    re.IGNORECASE,
)
_SENTINEL_HINT_RE = re.compile(
    r"(scroll[-_]?sentinel|infinite[-_]?sentinel|load[-_]?sentinel)",
    re.IGNORECASE,
)
_END_TEXT_RE = re.compile(
    r"(no\s+more\s+(?:items|results|posts)|end\s+of\s+(?:feed|results|list))",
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


def _find_container(soup: BeautifulSoup) -> Tag | None:
    for tag in soup.find_all(["div", "section", "ul", "main"]):
        if tag.has_attr("data-infinite-scroll") or tag.has_attr("data-has-more"):
            return tag
        blob = " ".join([str(tag.get("id", "")), " ".join(tag.get("class") or [])])
        if _CONTAINER_HINT_RE.search(blob):
            return tag
    for tag in soup.find_all(["div", "span"]):
        blob = " ".join([str(tag.get("id", "")), " ".join(tag.get("class") or [])])
        if _SENTINEL_HINT_RE.search(blob):
            return tag.parent if isinstance(tag.parent, Tag) else tag
    return None


def _count_items(container: Tag) -> int:
    items = container.select("[data-item-id], .feed-item, article, li.item")
    if items:
        return len(items)
    return len(container.find_all("li", recursive=False))


def _has_more(container: Tag, soup: BeautifulSoup) -> bool:
    attr = str(container.get("data-has-more", "")).lower()
    if attr == "false":
        return False
    if attr == "true":
        return True
    text = soup.get_text(" ", strip=True)
    return not bool(_END_TEXT_RE.search(text))


class InfiniteScrollHandler:
    """Detect infinite scroll containers and emit bounded scroll actions."""

    pattern_id: str = "infinite_scroll"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if an infinite scroll container or sentinel is detected."""
        if snapshot.metadata.get("infinite_scroll") is True:
            return True
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return _find_container(soup) is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit bounded scroll action(s) if more items remain to be loaded."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        container = _find_container(soup)
        if container is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        item_count = _count_items(container)
        more_available = _has_more(container, soup)
        next_cursor = str(container.get("data-next-cursor", ""))

        if not more_available:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=True,
                actions=(),
                extracted={
                    "item_count": item_count,
                    "has_more": False,
                    "end_reached": True,
                    "next_cursor": next_cursor,
                },
                attempts=1,
            )

        steps = max(1, min(max_attempts, int(snapshot.metadata.get("scroll_steps", 1))))
        target_sel = _selector(container)
        actions = tuple(
            PatternAction(
                kind="scroll",
                selector=target_sel,
                value="bottom",
                note=f"Scroll step {idx + 1}/{steps} to trigger infinite load",
            )
            for idx in range(steps)
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=actions,
            extracted={
                "item_count": item_count,
                "has_more": True,
                "end_reached": False,
                "next_cursor": next_cursor,
            },
            attempts=steps,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that scrolling loaded new items, updated cursor, or reached end."""
        b_soup = BeautifulSoup(before.html, "html.parser")
        a_soup = BeautifulSoup(after.html, "html.parser")
        b_container = _find_container(b_soup)
        a_container = _find_container(a_soup)
        if b_container is None or a_container is None:
            return False
        if _count_items(a_container) > _count_items(b_container):
            return True
        if not _has_more(a_container, a_soup) and _has_more(b_container, b_soup):
            return True
        b_cursor = str(b_container.get("data-next-cursor", ""))
        a_cursor = str(a_container.get("data-next-cursor", ""))
        return bool(a_cursor and a_cursor != b_cursor)


HANDLER = InfiniteScrollHandler()

__all__ = ["InfiniteScrollHandler", "HANDLER"]
