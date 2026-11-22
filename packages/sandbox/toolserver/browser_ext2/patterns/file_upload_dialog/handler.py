"""File upload dialog pattern handler for Ext2 browser automation."""

from __future__ import annotations

from typing import Any

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_UPLOADED_MARKERS = ("uploaded", "upload complete", "100%", "attached:")


def _css_selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id:
        return f"#{tag_id}"
    name = tag.get("name")
    if isinstance(name, str) and name:
        return f"{tag.name}[name='{name}']"
    return str(tag.name)


def _find_upload_button(soup: BeautifulSoup) -> Tag | None:
    for btn in soup.select("button, input[type='submit']"):
        if btn.has_attr("disabled"):
            continue
        label = (btn.get_text(" ", strip=True) or str(btn.get("value") or "")).lower()
        if any(word in label for word in ("upload", "attach", "submit")):
            return btn
    return None


def _uploaded_filenames(soup: BeautifulSoup) -> list[str]:
    items = soup.select("[data-uploaded-file], .uploaded-file, .file-list li")
    return [
        item.get_text(" ", strip=True) for item in items if item.get_text(strip=True)
    ]


class FileUploadDialogHandler:
    """Detects file upload inputs/dropzones and emits bounded upload actions."""

    pattern_id: str = "file_upload_dialog"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a file input or upload dropzone is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        if soup.select_one("input[type='file']") is not None:
            return True
        return soup.select_one("[data-upload], .dropzone, .file-upload") is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit upload action targeting the file input and optional submit button."""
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
        file_input = soup.select_one("input[type='file']")
        dropzone = soup.select_one("[data-upload], .dropzone, .file-upload")
        target = file_input or dropzone
        if target is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )

        accept = str(target.get("accept") or "*")
        multiple = target.has_attr("multiple")
        file_path = str(snapshot.metadata.get("file_path") or "fixture_upload.txt")
        actions: list[PatternAction] = [
            PatternAction(
                kind="upload",
                selector=_css_selector(target),
                value=file_path,
                note=f"Attach file (accept={accept}, multiple={multiple})",
            )
        ]

        submit_btn = _find_upload_button(soup)
        if submit_btn is not None and max_attempts >= 2:
            actions.append(
                PatternAction(
                    kind="click",
                    selector=_css_selector(submit_btn),
                    value=submit_btn.get_text(" ", strip=True) or "Upload",
                    note="Submit uploaded file",
                )
            )

        extracted: dict[str, Any] = {
            "accept": accept,
            "multiple": multiple,
            "existing_files": _uploaded_filenames(soup),
        }
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions),
            extracted=extracted,
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that a file was attached or upload completed."""
        before_files = _uploaded_filenames(BeautifulSoup(before.html, "html.parser"))
        after_files = _uploaded_filenames(BeautifulSoup(after.html, "html.parser"))
        if len(after_files) > len(before_files):
            return True
        after_lower = after.text.lower()
        before_lower = before.text.lower()
        return any(
            marker in after_lower and marker not in before_lower
            for marker in _UPLOADED_MARKERS
        )


HANDLER = FileUploadDialogHandler()

__all__ = ["HANDLER", "FileUploadDialogHandler"]
