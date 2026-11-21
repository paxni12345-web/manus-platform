"""Rate-limited InputEvent injector gated by active takeover state.

Callers: takeover WS router and unit tests.
Constraints: Rejects events when takeover is not active; drops events over rate cap.
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.takeover import InputEvent
from packages.sandbox.toolserver.services.takeover_state import TakeoverStateMachine


class InputRateLimitError(RuntimeError):
    """Raised or returned when input events exceed the per-second rate cap."""


@dataclass
class InputInjector:
    """Validates, rate-limits, and forwards InputEvents during active takeover."""

    takeover: TakeoverStateMachine
    max_events_per_sec: int = 60
    _clock: Callable[[], float] = time.monotonic
    _sink: Callable[[InputEvent], Awaitable[None]] | None = None
    _timestamps: deque[float] = field(default_factory=deque)
    injected_count: int = 0
    dropped_count: int = 0

    async def inject(self, event: InputEvent) -> bool:
        """Forward `event` if takeover is active and within rate limit.

        Returns True if injected, False if dropped due to rate limiting.
        Raises AppError(TAKEOVER_CONFLICT) if takeover is not active.
        """
        if not self.takeover.is_active:
            raise AppError(
                ErrorCode.TAKEOVER_CONFLICT,
                "Cannot inject input: takeover is not active",
                details={"state": str(self.takeover.state)},
            )

        now = self._clock()
        cutoff = now - 1.0
        while self._timestamps and self._timestamps[0] < cutoff:
            self._timestamps.popleft()

        cap = min(
            self.max_events_per_sec,
            event.rate_per_sec if event.rate_per_sec > 1 else self.max_events_per_sec,
        )
        if len(self._timestamps) >= cap:
            self.dropped_count += 1
            return False

        self._timestamps.append(now)
        self.injected_count += 1
        if self._sink is not None:
            await self._sink(event)
        return True
