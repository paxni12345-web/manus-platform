"""Cookie banner pattern handler: safely reject or dismiss non-essential cookies."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_BANNER_HINT_RE = re.compile(
    r"(cookie|consent|gdpr|ccpa|privacy[-_ ]?(?:banner|notice|modal|popup)|"
    r"onetrust|cookiebot)",
    re.IGNORECASE,
)
_UNSAFE_LABEL_RE = re.compile(
    r"(accept\s*all|allow\s*all|agree\s*(?:&|and)?\s*(?:continue|close|buy)?|"
    r"i\s*agree|yes,?\s*i\s*accept|subscribe|consent\s*all|ยอมรับทั้งหมด)",
    re.IGNORECASE,
)
_REJECT_LABEL_RE = re.compile(
    r"(reject\s*all|reject|decline|deny|refuse|necessary\s*only|essential\s*only|"
    r"only\s*necessary|opt\s*out|ปฏิเสธ|เฉพาะที่จำเป็น)",
    re.IGNORECASE,
)
_DISMISS_LABEL_RE = re.compile(
    r"^(close|dismiss|no\s*thanks|skip|×|✕|x|ปิด)$",
    re.IGNORECASE,
)


def _css_selector(tag: Tag) -> str:
    """Build a deterministic CSS selector for a BeautifulSoup Tag."""
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id.strip():
        return f"#{tag_id.strip()}"
    classes = tag.get("class")
    if isinstance(classes, list) and classes:
        joined = ".".join(str(c) for c in classes[:2] if c)
        if joined:
            return f"{tag.name}.{joined}"
    data_testid = tag.get("data-testid")
    if isinstance(data_testid, str) and data_testid.strip():
        return f'{tag.name}[data-testid="{data_testid.strip()}"]'
    return tag.name


def _element_label(tag: Tag) -> str:
    """Extract normalized human-readable label from a button or link."""
    text = " ".join(tag.get_text(" ", strip=True).split())
    if text:
        return text
    aria = tag.get("aria-label")
    if isinstance(aria, str):
        return " ".join(aria.split())
    title = tag.get("title")
    if isinstance(title, str):
        return " ".join(title.split())
    return ""


def _is_hidden(tag: Tag) -> bool:
    """Return True if the tag has explicit hidden/aria-hidden markers."""
    if tag.has_attr("hidden"):
        return True
    if str(tag.get("aria-hidden", "")).lower() == "true":
        return True
    style = str(tag.get("style", "")).lower().replace(" ", "")
    return "display:none" in style or "visibility:hidden" in style


def _find_banner(soup: BeautifulSoup) -> Tag | None:
    """Locate a visible cookie consent banner container."""
    for tag in soup.find_all(["div", "section", "aside", "dialog", "form"]):
        if _is_hidden(tag):
            continue
        attrs_blob = " ".join(
            [
                str(tag.get("id", "")),
                " ".join(tag.get("class") or []),
                str(tag.get("aria-label", "")),
                str(tag.get("data-testid", "")),
            ]
        )
        if _BANNER_HINT_RE.search(attrs_blob):
            if tag.find(["button", "a", "input"]):
                return tag
    return None


class CookieBannerHandler:
    """Reject or dismiss non-essential cookie banners without accepting tracking."""

    pattern_id: str = "cookie_banner"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a visible cookie consent banner is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return _find_banner(soup) is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Select a safe reject/dismiss control, or hand off if only accept exists."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        banner = _find_banner(soup)
        if banner is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        controls = [
            c
            for c in banner.find_all(["button", "a", "input"])
            if not _is_hidden(c) and not c.has_attr("disabled")
        ]

        reject_target: tuple[Tag, str] | None = None
        dismiss_target: tuple[Tag, str] | None = None

        for ctrl in controls:
            label = _element_label(ctrl)
            if not label and ctrl.name == "input":
                label = str(ctrl.get("value", "")).strip()
            if not label or _UNSAFE_LABEL_RE.search(label):
                continue
            if _REJECT_LABEL_RE.search(label) and reject_target is None:
                reject_target = (ctrl, label)
            elif _DISMISS_LABEL_RE.search(label) and dismiss_target is None:
                dismiss_target = (ctrl, label)

        chosen = reject_target or dismiss_target
        if chosen is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=False,
                requires_handoff=True,
                handoff_reason=(
                    "No safe reject or dismiss button found; "
                    "refusing to click accept/subscribe."
                ),
                attempts=min(1, max_attempts),
            )

        tag, label = chosen
        action = PatternAction(
            kind="click",
            selector=_css_selector(tag),
            value=label,
            note="Reject or dismiss non-essential cookies safely",
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(action,),
            extracted={
                "selected_label": label,
                "rejected_non_essential": reject_target is not None,
            },
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that the cookie banner was present before and dismissed after."""
        return self.detect(before) and not self.detect(after)


HANDLER = CookieBannerHandler()

__all__ = ["CookieBannerHandler", "HANDLER"]
