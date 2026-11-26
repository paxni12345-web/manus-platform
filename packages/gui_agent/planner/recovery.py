"""Safe GUI error recovery planner that never destroys unsaved work."""

from __future__ import annotations

import re
from enum import StrEnum
from typing import Final

from pydantic import BaseModel, ConfigDict

from packages.contracts.gui import GuiActionKind, GuiActionSpec


class RecoveryStrategy(StrEnum):
    """Recovery strategies ordered by safety."""

    dismiss_dialog = "dismiss_dialog"
    navigate_back = "navigate_back"
    relaunch_app = "relaunch_app"
    save_prompt_abort = "save_prompt_abort"


class RecoveryPlan(BaseModel):
    """Proposed recovery action sequence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    strategy: RecoveryStrategy
    actions: tuple[GuiActionSpec, ...]
    reason: str
    preserves_unsaved_work: bool = True


_UNSAVED_WORK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?:save\s+changes|unsaved|don't\s+save|discard\s+changes|want\s+to\s+save)",
    re.IGNORECASE,
)


class RecoveryPlanner:
    """Computes non-destructive recovery plans when GUI actions fail or stall."""

    def plan_recovery(
        self,
        *,
        ocr_text: str,
        window_title: str = "",
        app_name: str = "",
        attempt: int = 0,
    ) -> RecoveryPlan:
        """Select a recovery strategy while protecting any unsaved user work."""
        combined = f"{window_title}\n{ocr_text}"
        if _UNSAVED_WORK_PATTERN.search(combined):
            return RecoveryPlan(
                strategy=RecoveryStrategy.save_prompt_abort,
                actions=(),
                reason=(
                    "Unsaved work prompt detected; aborting destructive recovery "
                    "to preserve user changes"
                ),
                preserves_unsaved_work=True,
            )

        if attempt <= 0:
            return RecoveryPlan(
                strategy=RecoveryStrategy.dismiss_dialog,
                actions=(GuiActionSpec(kind=GuiActionKind.key, keys=("Escape",)),),
                reason="Attempt to dismiss blocking modal or tooltip with Escape",
                preserves_unsaved_work=True,
            )

        if attempt == 1:
            return RecoveryPlan(
                strategy=RecoveryStrategy.navigate_back,
                actions=(GuiActionSpec(kind=GuiActionKind.key, keys=("Alt", "Left")),),
                reason="Attempt to navigate back to previous screen",
                preserves_unsaved_work=True,
            )

        if app_name:
            return RecoveryPlan(
                strategy=RecoveryStrategy.relaunch_app,
                actions=(GuiActionSpec(kind=GuiActionKind.open_app, text=app_name),),
                reason=f"Relaunch '{app_name}' after repeated failures",
                preserves_unsaved_work=True,
            )

        return RecoveryPlan(
            strategy=RecoveryStrategy.dismiss_dialog,
            actions=(GuiActionSpec(kind=GuiActionKind.wait, amount=1),),
            reason="Wait briefly before re-observing screen",
            preserves_unsaved_work=True,
        )
