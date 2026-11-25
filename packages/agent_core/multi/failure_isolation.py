"""Subagent failure isolation with timeouts, retries, replacement, and skipping."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class IsolatedOutcome:
    """Outcome of running a subagent under failure isolation."""

    agent_id: str
    succeeded: bool
    value: object = None
    attempts: int = 0
    replaced_by: str | None = None
    error: str | None = None


class FailureIsolator:
    """Runs subagents with timeout, retry, replacement, and graceful skip."""

    async def run_isolated(
        self,
        *,
        agent_id: str,
        fn: Callable[[], Awaitable[T]],
        timeout_seconds: float = 30.0,
        max_retries: int = 1,
        replacement_fn: Callable[[], Awaitable[T]] | None = None,
        replacement_id: str | None = None,
    ) -> IsolatedOutcome:
        """Execute fn with timeout/retry; fall back to replacement or skip."""
        last_error: str | None = None
        attempts = 0
        for _ in range(max_retries + 1):
            attempts += 1
            try:
                value = await asyncio.wait_for(fn(), timeout=timeout_seconds)
                return IsolatedOutcome(
                    agent_id=agent_id,
                    succeeded=True,
                    value=value,
                    attempts=attempts,
                )
            except (Exception, asyncio.CancelledError) as exc:  # noqa: BLE001
                last_error = str(exc) or type(exc).__name__

        if replacement_fn is not None:
            try:
                value = await asyncio.wait_for(
                    replacement_fn(), timeout=timeout_seconds
                )
                return IsolatedOutcome(
                    agent_id=agent_id,
                    succeeded=True,
                    value=value,
                    attempts=attempts + 1,
                    replaced_by=replacement_id or f"{agent_id}_replacement",
                )
            except (Exception, asyncio.CancelledError) as exc:  # noqa: BLE001
                last_error = str(exc) or type(exc).__name__

        return IsolatedOutcome(
            agent_id=agent_id,
            succeeded=False,
            attempts=attempts,
            error=last_error,
        )


__all__ = ["FailureIsolator", "IsolatedOutcome"]
