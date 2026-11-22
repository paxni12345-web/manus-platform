"""Multi-step wizard pattern handler for Ext2 browser automation."""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)

_STEP_NUM_RE = re.compile(r"step\s+(\d+)\s+(?:of|/)\s+(\d+)", re.IGNORECASE)
_NEXT_LABELS = ("next", "continue", "proceed", "step forward", "submit", "finish")
_DONE_MARKERS = ("completed", "submitted", "thank you", "wizard complete", "all done")


def _css_selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id:
        return f"#{tag_id}"
    data_test = tag.get("data-testid")
    if isinstance(data_test, str) and data_test:
        return f"[data-testid='{data_test}']"
    name = tag.get("name")
    if isinstance(name, str) and name:
        return f"{tag.name}[name='{name}']"
    return str(tag.name)


def _extract_step_info(soup: BeautifulSoup) -> tuple[int, int, str]:
    progress = soup.select_one("[role='progressbar']")
    if progress is not None:
        val_now = progress.get("aria-valuenow")
        val_max = progress.get("aria-valuemax")
        if isinstance(val_now, str) and isinstance(val_max, str):
            if val_now.isdigit() and val_max.isdigit():
                return int(val_now), int(val_max), progress.get_text(strip=True)

    active_step = soup.select_one(
        "[aria-current='step'], .step.active, [data-step].active"
    )
    all_steps = soup.select("[data-step], .step, [role='tab']")
    if active_step is not None and all_steps:
        idx = 1
        for i, item in enumerate(all_steps, start=1):
            if item is active_step:
                idx = i
                break
        return idx, len(all_steps), active_step.get_text(" ", strip=True)

    text = soup.get_text(" ", strip=True)
    match = _STEP_NUM_RE.search(text)
    if match:
        return int(match.group(1)), int(match.group(2)), ""
    return 1, max(1, len(all_steps)), ""


def _find_next_button(soup: BeautifulSoup) -> Tag | None:
    for btn in soup.select("button, input[type='submit'], a[role='button']"):
        if btn.has_attr("disabled"):
            continue
        label = btn.get_text(" ", strip=True) or str(btn.get("value") or "")
        if any(tok in label.lower() for tok in _NEXT_LABELS):
            return btn
    return None


class MultiStepWizardHandler:
    """Detects and advances multi-step form wizards safely within max_attempts."""

    pattern_id: str = "multi_step_wizard"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True when a multi-step wizard or stepper UI is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        wizard = soup.select_one(
            "[data-wizard], .wizard, .stepper, [role='progressbar']"
        )
        steps = soup.select("[data-step], .step, [aria-current='step']")
        has_next = _find_next_button(soup) is not None
        if wizard is not None and (len(steps) >= 2 or has_next):
            return True
        if len(steps) >= 2 and has_next:
            return True
        return bool(_STEP_NUM_RE.search(snapshot.text)) and has_next

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Emit fill actions for current step inputs and click Next/Submit."""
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
        current_step, total_steps, step_label = _extract_step_info(soup)
        actions: list[PatternAction] = []

        scope: Tag | BeautifulSoup = (
            soup.select_one("[data-step-panel].active, .step-panel.active") or soup
        )
        for inp in scope.select("input:not([type='hidden']):not([type='submit'])"):
            if inp.has_attr("disabled"):
                continue
            val = inp.get("value")
            if isinstance(val, str) and val.strip():
                continue
            placeholder = str(inp.get("placeholder") or inp.get("name") or "value")
            actions.append(
                PatternAction(
                    kind="fill",
                    selector=_css_selector(inp),
                    value=f"sample-{placeholder}",
                    note=f"Fill step {current_step} field",
                )
            )

        next_btn = _find_next_button(soup)
        if next_btn is not None:
            btn_text = next_btn.get_text(" ", strip=True) or str(
                next_btn.get("value") or "Next"
            )
            actions.append(
                PatternAction(
                    kind="click",
                    selector=_css_selector(next_btn),
                    value=btn_text,
                    note=f"Advance from step {current_step} of {total_steps}",
                )
            )

        bounded_actions = tuple(actions[: max(1, max_attempts * 2)])
        extracted: dict[str, Any] = {
            "current_step": current_step,
            "total_steps": total_steps,
            "step_label": step_label,
        }
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=bool(bounded_actions),
            actions=bounded_actions,
            extracted=extracted,
            attempts=1,
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that the wizard advanced to a later step or completed."""
        after_lower = after.text.lower()
        if any(marker in after_lower for marker in _DONE_MARKERS):
            return True
        before_soup = BeautifulSoup(before.html, "html.parser")
        after_soup = BeautifulSoup(after.html, "html.parser")
        before_step, _, before_label = _extract_step_info(before_soup)
        after_step, _, after_label = _extract_step_info(after_soup)
        return after_step > before_step or (
            bool(after_label) and after_label != before_label
        )


HANDLER = MultiStepWizardHandler()

__all__ = ["HANDLER", "MultiStepWizardHandler"]
