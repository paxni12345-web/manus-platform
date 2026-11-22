"""Lazy-loaded images browser pattern handler.

Detects images with loading="lazy" or deferred data-src attributes and emits
scroll-into-view actions so images hydrate cleanly. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)

_LAZY_SELECTOR = 'img[loading="lazy"], img[data-src], img[data-lazy-src]'


class LazyImagesHandler:
    """Detects deferred/lazy images and emits bounded scroll actions."""

    pattern_id: str = "lazy_images"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if unloaded lazy images are present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        for img in soup.select(_LAZY_SELECTOR):
            if img.get("data-src") or img.get("data-lazy-src"):
                return True
            if img.get("loading") == "lazy" and img.get("data-loaded") != "true":
                return True
        return False

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit scroll_into_view actions for up to max_attempts lazy images."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        soup = BeautifulSoup(snapshot.html, "lxml")
        targets = [
            img
            for img in soup.select(_LAZY_SELECTOR)
            if img.get("data-src")
            or img.get("data-lazy-src")
            or img.get("data-loaded") != "true"
        ]
        if not targets:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        selected = targets[:max_attempts]
        actions = tuple(
            PatternAction(
                kind="scroll_into_view",
                selector=f"#{el['id']}"
                if el.get("id")
                else f"img:nth-of-type({idx + 1})",
                value=str(
                    el.get("data-src") or el.get("data-lazy-src") or el.get("src", "")
                ),
                note="Trigger lazy image hydration",
            )
            for idx, el in enumerate(selected)
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=actions,
            extracted={"lazy_count": len(targets), "scrolled_count": len(selected)},
            attempts=min(len(selected), max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when lazy images were present before and hydrated after."""
        return self.detect(before) and not self.detect(after)


HANDLER: PatternHandler = LazyImagesHandler()
