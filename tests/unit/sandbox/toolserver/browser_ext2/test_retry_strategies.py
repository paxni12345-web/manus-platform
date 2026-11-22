"""Unit tests for browser_ext2.retry_strategies."""

from __future__ import annotations

from packages.sandbox.toolserver.browser_ext2.retry_strategies import (
    RetryStrategy,
    execute_retry_strategies,
)


def test_never_repeats_already_tried_strategy() -> None:
    called: list[RetryStrategy] = []

    def executor(strategy: RetryStrategy) -> bool:
        called.append(strategy)
        return strategy == RetryStrategy.KEYBOARD_ACTIVATE

    res = execute_retry_strategies(
        executor,
        already_tried=[RetryStrategy.SCROLL_INTO_VIEW],
    )
    assert res.succeeded is True
    assert res.winning_strategy == RetryStrategy.KEYBOARD_ACTIVATE
    assert RetryStrategy.SCROLL_INTO_VIEW not in called
    assert called == [
        RetryStrategy.COORDINATE_CLICK,
        RetryStrategy.KEYBOARD_ACTIVATE,
    ]
    assert len(called) == len(set(called))
