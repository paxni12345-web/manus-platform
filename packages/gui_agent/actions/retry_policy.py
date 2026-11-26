"""Escalating retry policy across a11y, coordinate, and shortcut methods."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class RetryMethod(StrEnum):
    """Action grounding/execution fallback tiers."""

    a11y = "a11y"
    coordinate = "coordinate"
    shortcut = "shortcut"


class RetryDecision(BaseModel):
    """Next retry method or exhaustion decision."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    should_retry: bool
    method: RetryMethod | None = None
    attempt_in_method: int = 0


class RetryPolicy:
    """Escalates retries across methods without exceeding per-method caps."""

    _ORDER: tuple[RetryMethod, ...] = (
        RetryMethod.a11y,
        RetryMethod.coordinate,
        RetryMethod.shortcut,
    )

    def __init__(self, max_attempts_per_method: int = 2) -> None:
        if max_attempts_per_method <= 0:
            raise ValueError("max_attempts_per_method must be positive")
        self.max_attempts_per_method = max_attempts_per_method
        self._counts: dict[RetryMethod, int] = {m: 0 for m in self._ORDER}

    def next_attempt(self) -> RetryDecision:
        """Select the next eligible method or report exhaustion."""
        for method in self._ORDER:
            count = self._counts[method]
            if count < self.max_attempts_per_method:
                self._counts[method] = count + 1
                return RetryDecision(
                    should_retry=True,
                    method=method,
                    attempt_in_method=count + 1,
                )
        return RetryDecision(should_retry=False, method=None, attempt_in_method=0)

    def attempts_for(self, method: RetryMethod) -> int:
        """Return how many attempts have been issued for `method`."""
        return self._counts[method]


__all__ = ["RetryDecision", "RetryMethod", "RetryPolicy"]
