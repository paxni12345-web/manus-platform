"""Range slider browser pattern handler.

Detects input[type="range"] or role="slider" controls and emits bounded value
adjustment actions within min/max constraints. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class RangeSliderHandler:
    """Handles range slider inputs and ARIA slider widgets."""

    pattern_id: str = "range_slider"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if a range input or ARIA slider is present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(soup.select('input[type="range"], [role="slider"]'))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Compute bounded target value and emit set_range action."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        soup = BeautifulSoup(snapshot.html, "lxml")
        slider = soup.select_one('input[type="range"], [role="slider"]')
        if slider is None:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        min_v = int(str(slider.get("min") or slider.get("aria-valuemin") or "0"))
        max_v = int(str(slider.get("max") or slider.get("aria-valuemax") or "100"))
        raw_target = snapshot.metadata.get("target_value")
        target = (
            int(raw_target) if isinstance(raw_target, int) else (min_v + max_v) // 2
        )
        bounded = max(min_v, min(target, max_v))
        selector = (
            f"#{slider['id']}"
            if slider.get("id")
            else 'input[type="range"], [role="slider"]'
        )
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(
                PatternAction(
                    kind="set_value",
                    selector=selector,
                    value=str(bounded),
                    note="Set slider within [min, max] bounds",
                ),
            ),
            extracted={"min": min_v, "max": max_v, "target": bounded},
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True if slider value changed between before and after."""
        if not self.detect(before) or not self.detect(after):
            return False
        b_el = BeautifulSoup(before.html, "lxml").select_one(
            'input[type="range"], [role="slider"]'
        )
        a_el = BeautifulSoup(after.html, "lxml").select_one(
            'input[type="range"], [role="slider"]'
        )
        if b_el is None or a_el is None:
            return False
        b_val = str(b_el.get("value") or b_el.get("aria-valuenow") or "")
        a_val = str(a_el.get("value") or a_el.get("aria-valuenow") or "")
        return a_val != b_val


HANDLER: PatternHandler = RangeSliderHandler()
