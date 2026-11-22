"""Safe overlay dismisser (cookie banners, popups, newsletters, chat widgets).

Never clicks binding legal acceptance (Agree & Buy, Accept All, Subscribe).
Callers: browser_ext2 core loop, pattern handlers.
Constraints: ADR-003 compliant; Rule #16 compliant.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag

_OVERLAY_HINTS = (
    "cookie",
    "consent",
    "gdpr",
    "popup",
    "modal",
    "newsletter",
    "subscribe",
    "chat-widget",
    "intercom",
    "banner",
)
_SAFE_DISMISS_RE = re.compile(
    r"\b(reject(\s+all)?|decline|necessary\s+only|essential\s+only|"
    r"close|dismiss|no\s+thanks|skip|not\s+now)\b|^[×✕✖]$",
    re.IGNORECASE,
)
_UNSAFE_BINDING_RE = re.compile(
    r"\b(accept(\s+all)?|agree(\s*&\s*buy)?|i\s+agree|subscribe|sign\s*up|"
    r"confirm\s+purchase|terms\s+and\s+conditions|allow\s+all)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class OverlayCandidate:
    """Detected overlay action button or link."""

    kind: str
    selector: str
    label: str
    safe: bool


@dataclass(frozen=True, slots=True)
class OverlayDismissResult:
    """Result of inspecting and safely dismissing page overlays."""

    detected: bool
    dismissed: bool
    requires_handoff: bool
    handoff_reason: str
    chosen_action: OverlayCandidate | None
    skipped_unsafe: tuple[OverlayCandidate, ...]


def _tag_selector(tag: Tag) -> str:
    if tag.get("id"):
        return f"#{tag['id']}"
    if tag.get("data-testid"):
        return f"[data-testid='{tag['data-testid']}']"
    return tag.name


def _is_overlay_container(tag: Tag) -> str | None:
    attrs_str = " ".join(
        [
            str(tag.get("id", "")),
            " ".join(tag.get("class") or ()),
            str(tag.get("role", "")),
            str(tag.get("aria-label", "")),
        ]
    ).lower()
    for hint in _OVERLAY_HINTS:
        if hint in attrs_str:
            return hint
    return None


def inspect_overlays(html: str) -> list[OverlayCandidate]:
    """Identify overlay containers and classify their buttons as safe or unsafe."""
    soup = BeautifulSoup(html, "html.parser")
    candidates: list[OverlayCandidate] = []
    seen: set[tuple[str, str]] = set()

    for container in soup.find_all(True):
        kind = _is_overlay_container(container)
        if not kind:
            continue
        for btn in container.find_all(["button", "a"]):
            label = " ".join(btn.get_text(" ", strip=True).split())
            if not label:
                label = str(btn.get("aria-label", "")).strip()
            if not label:
                continue
            sel = _tag_selector(btn)
            key = (sel, label)
            if key in seen:
                continue
            seen.add(key)
            is_unsafe = bool(_UNSAFE_BINDING_RE.search(label))
            is_safe = bool(_SAFE_DISMISS_RE.search(label)) and not is_unsafe
            if is_safe or is_unsafe:
                candidates.append(
                    OverlayCandidate(
                        kind=kind,
                        selector=sel,
                        label=label,
                        safe=is_safe,
                    )
                )
    return candidates


def dismiss_safe_overlays(html: str) -> OverlayDismissResult:
    """Select non-binding dismiss actions; request handoff if only binding exists."""
    candidates = inspect_overlays(html)
    if not candidates:
        return OverlayDismissResult(
            detected=False,
            dismissed=False,
            requires_handoff=False,
            handoff_reason="",
            chosen_action=None,
            skipped_unsafe=(),
        )
    safe = [c for c in candidates if c.safe]
    unsafe = tuple(c for c in candidates if not c.safe)
    if safe:
        return OverlayDismissResult(
            detected=True,
            dismissed=True,
            requires_handoff=False,
            handoff_reason="",
            chosen_action=safe[0],
            skipped_unsafe=unsafe,
        )
    return OverlayDismissResult(
        detected=True,
        dismissed=False,
        requires_handoff=True,
        handoff_reason="overlay_requires_binding_acceptance",
        chosen_action=None,
        skipped_unsafe=unsafe,
    )
