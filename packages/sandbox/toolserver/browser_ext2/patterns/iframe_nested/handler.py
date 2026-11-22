"""Nested iframe pattern handler: resolve frame chains and detect restricted frames."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_SENSITIVE_FRAME_RE = re.compile(
    r"(recaptcha|hcaptcha|turnstile|stripe\.com|checkout|accounts\.google|oauth)",
    re.IGNORECASE,
)


def _frame_selector(tag: Tag, index: int) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id.strip():
        return f"iframe#{tag_id.strip()}"
    name = tag.get("name")
    if isinstance(name, str) and name.strip():
        return f'iframe[name="{name.strip()}"]'
    title = tag.get("title")
    if isinstance(title, str) and title.strip():
        return f'iframe[title="{title.strip()}"]'
    return f"iframe:nth-of-type({index + 1})"


def _collect_frames(
    soup: BeautifulSoup, depth: int = 1
) -> list[dict[str, str | int | bool]]:
    frames: list[dict[str, str | int | bool]] = []
    for idx, iframe in enumerate(soup.find_all("iframe")):
        src = str(iframe.get("src", ""))
        srcdoc = str(iframe.get("srcdoc", ""))
        sandbox = str(iframe.get("sandbox", ""))
        selector = _frame_selector(iframe, idx)
        restricted = bool(_SENSITIVE_FRAME_RE.search(src)) or (
            bool(sandbox) and "allow-same-origin" not in sandbox
        )
        frames.append(
            {
                "selector": selector,
                "src": src,
                "depth": depth,
                "restricted": restricted,
                "has_srcdoc": bool(srcdoc.strip()),
            }
        )
        if srcdoc.strip():
            inner_soup = BeautifulSoup(srcdoc, "html.parser")
            frames.extend(_collect_frames(inner_soup, depth=depth + 1))
    return frames


class IframeNestedHandler:
    """Detect single or nested iframes and emit frame-switch actions."""

    pattern_id: str = "iframe_nested"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if one or more iframe elements are present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return soup.find("iframe") is not None

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Build frame-switch chain, or hand off if restricted/captcha frame."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        frames = _collect_frames(soup)
        if not frames:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        max_depth = max(int(f["depth"]) for f in frames)
        if any(bool(f["restricted"]) for f in frames):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=False,
                requires_handoff=True,
                handoff_reason=(
                    "Restricted, sandboxed, or sensitive auth/captcha iframe detected."
                ),
                extracted={"frame_count": len(frames), "max_depth": max_depth},
                attempts=min(1, max_attempts),
            )

        actions = tuple(
            PatternAction(
                kind="switch_frame",
                selector=str(f["selector"]),
                value=str(f["src"] or f"depth:{f['depth']}"),
                note=f"Switch into iframe at depth {f['depth']}",
            )
            for f in frames[:max_attempts]
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=actions,
            extracted={
                "frame_count": len(frames),
                "max_depth": max_depth,
                "frames": frames,
            },
            attempts=len(actions),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that active_frame metadata is set or frame state progressed."""
        if not self.detect(before):
            return False
        if after.metadata.get("active_frame"):
            return True
        return after.text != before.text


HANDLER = IframeNestedHandler()

__all__ = ["IframeNestedHandler", "HANDLER"]
