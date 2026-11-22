"""Modal dialog pattern handler: safely dismiss non-binding modals."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_UNSAFE_BTN_RE = re.compile(
    r"(agree\s*(?:&|and)?\s*buy|buy\s*now|confirm\s*(?:purchase|order)|"
    r"pay\s*now|subscribe(?:\s*now)?|accept\s*(?:terms|tos|all)|i\s*agree|"
    r"sign\s*up|binding)",
    re.IGNORECASE,
)
_SAFE_DISMISS_RE = re.compile(
    r"^(?:close|dismiss|cancel|no\s*thanks|not\s*now|maybe\s*later|"
    r"later|skip|×|✕|x|ปิด|ภายหลัง)$",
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


def _is_hidden(tag: Tag) -> bool:
    if tag.has_attr("hidden"):
        return True
    if str(tag.get("aria-hidden", "")).lower() == "true":
        return True
    style = str(tag.get("style", "")).lower().replace(" ", "")
    return "display:none" in style or "visibility:hidden" in style


def _find_modal(soup: BeautifulSoup) -> Tag | None:
    for dialog in soup.find_all("dialog"):
        if dialog.has_attr("open") and not _is_hidden(dialog):
            return dialog
    for tag in soup.find_all(["div", "section", "aside"]):
        if _is_hidden(tag):
            continue
        role = str(tag.get("role", "")).lower()
        aria_modal = str(tag.get("aria-modal", "")).lower()
        classes = [str(c).lower() for c in (tag.get("class") or [])]
        if role in {"dialog", "alertdialog"} or aria_modal == "true":
            return tag
        if "modal" in classes and ("show" in classes or "open" in classes):
            return tag
    return None


def _label(tag: Tag) -> str:
    text = " ".join(tag.get_text(" ", strip=True).split())
    if text:
        return text
    return " ".join(str(tag.get("aria-label", "")).split())


class ModalDialogHandler:
    """Dismiss non-binding modal dialogs; hand off binding/purchase modals."""

    pattern_id: str = "modal_dialog"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if an open/visible modal dialog is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return _find_modal(soup) is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Click a safe dismiss/close button, or hand off if only binding actions."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        modal = _find_modal(soup)
        if modal is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        for btn in modal.find_all(["button", "a"]):
            if _is_hidden(btn) or btn.has_attr("disabled"):
                continue
            text = _label(btn)
            if not text or _UNSAFE_BTN_RE.search(text):
                continue
            if _SAFE_DISMISS_RE.match(text):
                action = PatternAction(
                    kind="click",
                    selector=_selector(btn),
                    value=text,
                    note="Dismiss non-binding modal safely",
                )
                return PatternResult(
                    pattern_id=self.pattern_id,
                    detected=True,
                    succeeded=True,
                    actions=(action,),
                    extracted={"dismissed_via": text},
                    attempts=1,
                )

        if str(modal.get("data-escape-dismiss", "")).lower() == "true":
            action = PatternAction(
                kind="press_key",
                selector=_selector(modal),
                value="Escape",
                note="Dismiss modal with Escape key",
            )
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=True,
                actions=(action,),
                extracted={"dismissed_via": "Escape"},
                attempts=1,
            )

        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=False,
            requires_handoff=True,
            handoff_reason=(
                "Modal has no safe dismiss control; refusing binding/subscribe action."
            ),
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that the modal was open before and is closed/removed after."""
        return self.detect(before) and not self.detect(after)


HANDLER = ModalDialogHandler()

__all__ = ["ModalDialogHandler", "HANDLER"]
