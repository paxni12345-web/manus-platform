"""Geolocation permission prompt browser pattern handler.

Detects in-page geolocation permission prompts and safely denies or falls back
to manual location entry without spoofing coordinates. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class GeolocationPromptHandler:
    """Handles geolocation permission prompts safely without spoofing."""

    pattern_id: str = "geolocation_prompt"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a geolocation permission prompt is present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        if soup.select('[data-permission="geolocation"], [data-geo-prompt]'):
            return True
        lowered = snapshot.text.lower()
        return "share your location" in lowered or "ขอสิทธิ์ตำแหน่ง" in lowered

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Deny/dismiss geolocation prompt and prefer manual location fallback."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        soup = BeautifulSoup(snapshot.html, "lxml")
        deny_btn = soup.select_one("[data-geo-deny], [data-permission-deny]")
        selector = (
            f"#{deny_btn['id']}"
            if deny_btn is not None and deny_btn.get("id")
            else "[data-geo-deny]"
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(
                PatternAction(
                    kind="click",
                    selector=selector,
                    note="Deny geolocation prompt; use manual entry if needed",
                ),
            ),
            extracted={"decision": "deny", "selector": selector},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True when geolocation prompt is dismissed in after."""
        return self.detect(before) and not self.detect(after)


HANDLER: PatternHandler = GeolocationPromptHandler()
