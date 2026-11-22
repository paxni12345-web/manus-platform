"""Step difficulty estimator using prompt length, tool count, and failure history.

Callers: packages/llm/cascade/cascade_router.py and unit tests.
Constraints: Pure deterministic heuristic; zero DB or upper-layer dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from packages.contracts.llm import LLMRequest
from packages.llm.base import estimate_request_tokens


class DifficultyLevel(StrEnum):
    """Discrete difficulty tier for routing cascade decisions."""

    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


@dataclass(frozen=True, slots=True)
class DifficultySignals:
    """Extracted signals contributing to step difficulty score."""

    estimated_tokens: int
    tool_count: int
    message_count: int
    prior_failures: int
    step_kind: str


@dataclass(frozen=True, slots=True)
class DifficultyEstimate:
    """Result of evaluating step difficulty."""

    level: DifficultyLevel
    score: int
    signals: DifficultySignals


class DifficultyEstimator:
    """Deterministic scorer mapping request signals to DifficultyLevel."""

    def estimate(
        self,
        request: LLMRequest,
        *,
        step_kind: str = "act",
        prior_failures: int = 0,
    ) -> DifficultyEstimate:
        """Compute difficulty score and tier for a request."""
        tokens = estimate_request_tokens(request)
        tool_count = len(request.tools)
        msg_count = len(request.messages)

        score = 0
        if tokens >= 6000:
            score += 3
        elif tokens >= 1500:
            score += 2
        elif tokens >= 400:
            score += 1

        if tool_count >= 6:
            score += 2
        elif tool_count >= 2:
            score += 1

        if msg_count >= 10:
            score += 1

        if prior_failures >= 2:
            score += 4
        elif prior_failures == 1:
            score += 2

        if step_kind == "plan":
            score += 2
        elif step_kind in {"summarize", "extract"}:
            score = max(0, score - 1)

        if score >= 7:
            level = DifficultyLevel.critical
        elif score >= 4:
            level = DifficultyLevel.high
        elif score >= 2:
            level = DifficultyLevel.medium
        else:
            level = DifficultyLevel.low

        return DifficultyEstimate(
            level=level,
            score=score,
            signals=DifficultySignals(
                estimated_tokens=tokens,
                tool_count=tool_count,
                message_count=msg_count,
                prior_failures=prior_failures,
                step_kind=step_kind,
            ),
        )


__all__ = [
    "DifficultyEstimate",
    "DifficultyEstimator",
    "DifficultyLevel",
    "DifficultySignals",
]
