"""File download flow pattern handler for Ext2 browser automation."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_DOWNLOAD_EXTS = (".pdf", ".csv", ".xlsx", ".zip", ".json", ".tar.gz")
_DONE_MARKERS = ("download started", "downloaded", "download complete", "saved")


def _css_selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id:
        return f"#{tag_id}"
    data_test = tag.get("data-testid")
    if isinstance(data_test, str) and data_test:
        return f"[data-testid='{data_test}']"
    return str(tag.name)


def _find_download_targets(soup: BeautifulSoup) -> list[Tag]:
    targets: list[Tag] = []
    for anchor in soup.select("a[href]"):
        href = str(anchor.get("href") or "").lower()
        if anchor.has_attr("download") or any(
            href.endswith(ext) for ext in _DOWNLOAD_EXTS
        ):
            targets.append(anchor)
    for btn in soup.select("button[data-download], [data-download-url]"):
        if btn not in targets:
            targets.append(btn)
    return targets


class FileDownloadFlowHandler:
    """Detects downloadable links/buttons and emits bounded download actions."""

    pattern_id: str = "file_download_flow"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a download link or trigger is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return bool(_find_download_targets(soup))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Extract download targets and emit download/click actions."""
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
        targets = _find_download_targets(soup)
        primary = targets[0]
        href = str(primary.get("href") or primary.get("data-download-url") or "")
        filename = str(
            primary.get("download")
            or primary.get("data-download")
            or (href.rsplit("/", 1)[-1] if href else "download.bin")
        )
        actions = (
            PatternAction(
                kind="download",
                selector=_css_selector(primary),
                value=href or filename,
                note=f"Trigger download for {filename}",
            ),
        )
        extracted: dict[str, Any] = {
            "filename": filename,
            "url": href,
            "target_count": len(targets),
        }
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=actions,
            extracted=extracted,
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that download status transitioned to started/complete."""
        after_soup = BeautifulSoup(after.html, "html.parser")
        status_el = after_soup.select_one("[data-download-status]")
        if status_el is not None:
            status = str(status_el.get("data-download-status") or "").lower()
            if status in {"started", "complete", "completed"}:
                return True
        after_lower = after.text.lower()
        before_lower = before.text.lower()
        return any(
            marker in after_lower and marker not in before_lower
            for marker in _DONE_MARKERS
        )


HANDLER = FileDownloadFlowHandler()

__all__ = ["HANDLER", "FileDownloadFlowHandler"]
