"""PDF viewer pattern handler for Ext2 browser automation."""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_PAGE_RE = re.compile(r"page\s+(\d+)\s+(?:of|/)\s+(\d+)", re.IGNORECASE)


def _css_selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id:
        return f"#{tag_id}"
    return str(tag.name)


def _extract_pdf_state(soup: BeautifulSoup) -> dict[str, Any]:
    embed = soup.select_one(
        "embed[type='application/pdf'], object[type='application/pdf'], "
        "iframe[src*='.pdf'], [data-pdf-url]"
    )
    pdf_url = ""
    if embed is not None:
        pdf_url = str(
            embed.get("src") or embed.get("data") or embed.get("data-pdf-url") or ""
        )

    viewer = soup.select_one(".pdf-viewer, [data-pdf-page]")
    current_page = 1
    total_pages = 1
    if viewer is not None:
        p_attr = viewer.get("data-pdf-page")
        t_attr = viewer.get("data-pdf-total")
        if isinstance(p_attr, str) and p_attr.isdigit():
            current_page = int(p_attr)
        if isinstance(t_attr, str) and t_attr.isdigit():
            total_pages = int(t_attr)

    match = _PAGE_RE.search(soup.get_text(" ", strip=True))
    if match:
        current_page = int(match.group(1))
        total_pages = int(match.group(2))

    return {
        "pdf_url": pdf_url,
        "current_page": current_page,
        "total_pages": total_pages,
    }


class PdfViewerHandler:
    """Detects embedded PDF viewers and emits page navigation/extract actions."""

    pattern_id: str = "pdf_viewer"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if an embedded PDF or PDF viewer container is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return (
            soup.select_one(
                "embed[type='application/pdf'], object[type='application/pdf'], "
                "iframe[src*='.pdf'], .pdf-viewer, [data-pdf-url]"
            )
            is not None
        )

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Extract PDF metadata and emit next-page or text-extract actions."""
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        if max_attempts <= 0:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=False,
                attempts=0,
            )

        soup = BeautifulSoup(snapshot.html, "html.parser")
        state = _extract_pdf_state(soup)
        actions: list[PatternAction] = []

        next_btn = soup.select_one(
            "button[data-pdf-next], #pdf-next, button[aria-label*='Next']"
        )
        if next_btn is not None and not next_btn.has_attr("disabled"):
            actions.append(
                PatternAction(
                    kind="click",
                    selector=_css_selector(next_btn),
                    value="next_page",
                    note="Advance PDF viewer to next page",
                )
            )
        else:
            viewer = soup.select_one(
                ".pdf-viewer, embed[type='application/pdf'], iframe[src*='.pdf']"
            )
            selector = _css_selector(viewer) if viewer is not None else "body"
            actions.append(
                PatternAction(
                    kind="extract",
                    selector=selector,
                    value=str(state["pdf_url"]),
                    note="Extract PDF source metadata",
                )
            )

        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions),
            extracted=state,
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that the PDF viewer page changed or text was extracted."""
        before_state = _extract_pdf_state(BeautifulSoup(before.html, "html.parser"))
        after_state = _extract_pdf_state(BeautifulSoup(after.html, "html.parser"))
        return bool(after_state["current_page"] != before_state["current_page"])


HANDLER = PdfViewerHandler()

__all__ = ["HANDLER", "PdfViewerHandler"]
