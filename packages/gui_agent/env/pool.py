"""Pre-warmed GUI environment pool for fast session acquisition and clean release."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Callable

from packages.contracts.gui import GuiEnvKind
from packages.gui_agent.env.base import GuiEnvironment


class WarmEnvPool:
    """Maintains pre-warmed GuiEnvironment instances with clean reset on release."""

    def __init__(
        self,
        factory: Callable[[GuiEnvKind], GuiEnvironment],
        *,
        max_idle_per_kind: int = 4,
    ) -> None:
        self._factory = factory
        self._max_idle = max_idle_per_kind
        self._idle: dict[GuiEnvKind, list[GuiEnvironment]] = defaultdict(list)

    async def warmup(self, kind: GuiEnvKind, count: int = 1) -> int:
        """Pre-start up to count environments of the requested kind."""
        created = 0
        for _ in range(count):
            if len(self._idle[kind]) >= self._max_idle:
                break
            env = self._factory(kind)
            await env.start()
            self._idle[kind].append(env)
            created += 1
        return created

    async def acquire(
        self, kind: GuiEnvKind, *, timeout_seconds: float = 5.0
    ) -> GuiEnvironment:
        """Acquire a running environment within timeout_seconds."""

        async def _get_or_create() -> GuiEnvironment:
            bucket = self._idle[kind]
            while bucket:
                env = bucket.pop(0)
                if env.is_running:
                    return env
            env = self._factory(kind)
            await env.start()
            return env

        return await asyncio.wait_for(_get_or_create(), timeout=timeout_seconds)

    async def release(self, env: GuiEnvironment) -> None:
        """Reset transient state and return env to warm pool, or stop if full."""
        bucket = self._idle[env.env_kind]
        if not env.is_running or len(bucket) >= self._max_idle:
            await env.stop()
            return
        try:
            await env.reset()
        except Exception:
            await env.stop()
            return
        bucket.append(env)

    def idle_count(self, kind: GuiEnvKind) -> int:
        """Return number of warm idle environments for kind."""
        return len(self._idle[kind])

    async def shutdown(self) -> None:
        """Stop all idle environments in the pool."""
        for bucket in self._idle.values():
            while bucket:
                env = bucket.pop()
                await env.stop()
