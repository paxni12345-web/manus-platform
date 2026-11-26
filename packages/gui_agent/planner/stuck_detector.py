"""Stuck-loop detector for GUI agent observe-act cycles."""

from __future__ import annotations

from collections import deque
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from packages.contracts.gui import GuiActionSpec


class StuckReason(StrEnum):
    """Classified reason why the GUI agent is making no progress."""

    none = "none"
    screen_unchanged = "screen_unchanged"
    action_loop = "action_loop"
    ping_pong = "ping_pong"


class StuckAssessment(BaseModel):
    """Assessment returned after recording a step's screen hash and action."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    stuck: bool
    reason: StuckReason = StuckReason.none
    recommended_strategy: str = "continue"


class StuckDetector:
    """Detects unchanged screens, action loops, and 2-page ping-pong <= 5 steps."""

    def __init__(
        self,
        *,
        window_size: int = 5,
        unchanged_threshold: int = 3,
        ping_pong_threshold: int = 4,
    ) -> None:
        self._window_size = window_size
        self._unchanged_threshold = unchanged_threshold
        self._ping_pong_threshold = ping_pong_threshold
        self._history: deque[tuple[str, str]] = deque(maxlen=window_size)

    def record(self, screen_hash: str, action: GuiActionSpec) -> StuckAssessment:
        """Record a step and check for stuck patterns within the sliding window."""
        action_sig = f"{action.kind.value}:{action.x}:{action.y}:{action.text or ''}"
        self._history.append((screen_hash, action_sig))

        hashes = [h for h, _ in self._history]
        sigs = [s for _, s in self._history]

        if len(self._history) >= self._unchanged_threshold:
            tail = hashes[-self._unchanged_threshold :]
            if len(set(tail)) == 1:
                tail_sigs = sigs[-self._unchanged_threshold :]
                if len(set(tail_sigs)) == 1:
                    return StuckAssessment(
                        stuck=True,
                        reason=StuckReason.action_loop,
                        recommended_strategy="replan",
                    )
                return StuckAssessment(
                    stuck=True,
                    reason=StuckReason.screen_unchanged,
                    recommended_strategy="replan",
                )

        if len(hashes) >= self._ping_pong_threshold:
            recent = hashes[-self._ping_pong_threshold :]
            if (
                len(set(recent)) == 2
                and recent[0] == recent[2]
                and recent[1] == recent[3]
                and recent[0] != recent[1]
            ):
                return StuckAssessment(
                    stuck=True,
                    reason=StuckReason.ping_pong,
                    recommended_strategy="takeover",
                )

        return StuckAssessment(stuck=False)

    def reset(self) -> None:
        """Clear recorded step history."""
        self._history.clear()
