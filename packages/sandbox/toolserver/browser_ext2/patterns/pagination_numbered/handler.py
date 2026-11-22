"""Pagination numbered pattern handler: navigate numbered page links."""

from __future__ import annotations

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)


def _selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id.strip():
        return f"#{tag_id.strip()}"
    data_page = tag.get("data-page")
    if isinstance(data_page, str) and data_page.strip():
        return f'{tag.name}[data-page="{data_page.strip()}"]'
    href = tag.get("href")
    if isinstance(href, str) and href.strip():
        return f'{tag.name}[href="{href.strip()}"]'
    return tag.name


def _is_active(tag: Tag) -> bool:
    if str(tag.get("aria-current", "")).lower() == "page":
        return True
    classes = [str(c).lower() for c in (tag.get("class") or [])]
    if "active" in classes or "current" in classes:
        return True
    parent = tag.parent
    if isinstance(parent, Tag):
        p_classes = [str(c).lower() for c in (parent.get("class") or [])]
        if "active" in p_classes or "current" in p_classes:
            return True
    return False


def _extract_pages(soup: BeautifulSoup) -> tuple[dict[int, Tag], int | None]:
    pages: dict[int, Tag] = {}
    current_page: int | None = None
    containers = soup.find_all(["nav", "ul", "div"])
    for container in containers:
        aria = str(container.get("aria-label", "")).lower()
        classes = " ".join(str(c).lower() for c in (container.get("class") or []))
        if "pagination" not in aria and "pagination" not in classes:
            continue
        for item in container.find_all(["a", "button", "span"]):
            text = " ".join(item.get_text(" ", strip=True).split())
            if text.isdigit():
                num = int(text)
                pages[num] = item
                if _is_active(item):
                    current_page = num
        if len(pages) >= 2:
            return pages, current_page
        pages.clear()
        current_page = None
    return {}, None


class PaginationNumberedHandler:
    """Handle numbered pagination bars (1, 2, 3, ...)."""

    pattern_id: str = "pagination_numbered"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a numbered pagination bar with >= 2 pages is found."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        pages, _ = _extract_pages(soup)
        return len(pages) >= 2

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Click target_page from metadata or advance to current_page + 1."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        pages, current_page = _extract_pages(soup)
        if len(pages) < 2:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        sorted_nums = sorted(pages)
        curr = current_page if current_page is not None else sorted_nums[0]
        raw_target = snapshot.metadata.get("target_page")
        target = int(raw_target) if raw_target is not None else curr + 1

        if target == curr:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=True,
                actions=(),
                extracted={
                    "current_page": curr,
                    "target_page": target,
                    "available_pages": sorted_nums,
                },
                attempts=1,
            )

        target_tag = pages.get(target)
        if target_tag is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=True,
                actions=(),
                extracted={
                    "current_page": curr,
                    "target_page": target,
                    "at_last_page": curr >= sorted_nums[-1],
                    "available_pages": sorted_nums,
                },
                attempts=min(1, max_attempts),
            )

        action = PatternAction(
            kind="click",
            selector=_selector(target_tag),
            value=str(target),
            note=f"Navigate to numbered page {target}",
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(action,),
            extracted={
                "current_page": curr,
                "target_page": target,
                "available_pages": sorted_nums,
            },
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that the active page number changed between before and after."""
        _, b_curr = _extract_pages(BeautifulSoup(before.html, "html.parser"))
        _, a_curr = _extract_pages(BeautifulSoup(after.html, "html.parser"))
        if b_curr is None or a_curr is None:
            return False
        return a_curr != b_curr


HANDLER = PaginationNumberedHandler()

__all__ = ["PaginationNumberedHandler", "HANDLER"]
