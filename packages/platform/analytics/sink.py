"""Consent-gated analytics sink forwarding events only when opted-in.

Callers: Task lifecycle hooks and API analytics middleware.
Constraints: Never emits events when consent_analytics is False/None.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from packages.platform.analytics.events import AnalyticsEvent

EmitFn = Callable[[AnalyticsEvent], Awaitable[None]]


class AnalyticsSink:
    """Consent-enforcing product analytics emitter."""

    def __init__(self, *, emitter: EmitFn | None = None) -> None:
        self._emitter = emitter
        self.recorded: list[AnalyticsEvent] = []

    async def track(self, event: AnalyticsEvent, *, consent_analytics: bool) -> bool:
        """Emit event only if consent_analytics is explicitly True."""
        if not consent_analytics:
            return False
        self.recorded.append(event)
        if self._emitter is not None:
            await self._emitter(event)
        return True


__all__ = ["AnalyticsSink", "EmitFn"]
