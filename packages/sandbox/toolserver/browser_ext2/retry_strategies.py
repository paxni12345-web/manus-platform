"""Ordered non-repeating fallback retry strategies for failed browser actions.

Callers: browser_ext2 core execution loop.
Constraints: ADR-003 compliant; never repeats a strategy already attempted.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum


class RetryStrategy(StrEnum):
    """Ordered fallback strategies when a primary action fails."""

    SCROLL_INTO_VIEW = "scroll_into_view"
    COORDINATE_CLICK = "coordinate_click"
    KEYBOARD_ACTIVATE = "keyboard_activate"
    RELOAD_PAGE = "reload_page"


DEFAULT_STRATEGY_ORDER: tuple[RetryStrategy, ...] = (
    RetryStrategy.SCROLL_INTO_VIEW,
    RetryStrategy.COORDINATE_CLICK,
    RetryStrategy.KEYBOARD_ACTIVATE,
    RetryStrategy.RELOAD_PAGE,
)


@dataclass(frozen=True, slots=True)
class RetryAttempt:
    """Record of a single fallback strategy execution."""

    strategy: RetryStrategy
    succeeded: bool
    detail: str = ""


@dataclass(frozen=True, slots=True)
class RetryOutcome:
    """Aggregate result of executing fallback strategies."""

    succeeded: bool
    winning_strategy: RetryStrategy | None
    attempts: tuple[RetryAttempt, ...]


def execute_retry_strategies(
    executor: Callable[[RetryStrategy], bool],
    *,
    already_tried: Sequence[RetryStrategy] = (),
    order: Sequence[RetryStrategy] = DEFAULT_STRATEGY_ORDER,
) -> RetryOutcome:
    """Execute untried fallback strategies in order, never repeating any strategy."""
    tried_set: set[RetryStrategy] = set(already_tried)
    attempts: list[RetryAttempt] = []

    for strategy in order:
        if strategy in tried_set:
            continue
        tried_set.add(strategy)
        ok = executor(strategy)
        attempts.append(
            RetryAttempt(
                strategy=strategy,
                succeeded=ok,
                detail="ok" if ok else "failed",
            )
        )
        if ok:
            return RetryOutcome(
                succeeded=True,
                winning_strategy=strategy,
                attempts=tuple(attempts),
            )

    return RetryOutcome(
        succeeded=False,
        winning_strategy=None,
        attempts=tuple(attempts),
    )
