"""Turn-taking policy deciding when the voice agent should wait, respond, or clarify."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

TurnAction = Literal["wait", "respond", "clarify"]


@dataclass(frozen=True, slots=True)
class TurnDecision:
    """Decision on how the voice agent should act at the current moment."""

    action: TurnAction
    reason: str


class TurnTakingPolicy:
    """Prevents talking over the user and clarifies on low-confidence STT."""

    def __init__(self, min_confidence: float = 0.45) -> None:
        if not 0.0 <= min_confidence <= 1.0:
            raise ValueError("min_confidence must be in [0.0, 1.0]")
        self.min_confidence = min_confidence

    def decide(
        self,
        *,
        is_user_speaking: bool,
        endpoint_reached: bool,
        transcript: str,
        confidence: float = 1.0,
    ) -> TurnDecision:
        """Evaluate speaking state, endpointing, and STT confidence."""
        if is_user_speaking:
            return TurnDecision(action="wait", reason="user_still_speaking")
        if not endpoint_reached:
            return TurnDecision(action="wait", reason="endpoint_not_reached")
        if not transcript.strip():
            return TurnDecision(action="wait", reason="empty_transcript")
        if confidence < self.min_confidence:
            return TurnDecision(action="clarify", reason="low_stt_confidence")
        return TurnDecision(action="respond", reason="turn_complete")
