"""Chaos test: GUI warm environment pool exhaustion, timeouts, and recovery."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence

import pytest

from packages.contracts.gui import GuiEnvKind
from packages.gui_agent.env.linux_desktop import LinuxDesktopEnvironment
from packages.gui_agent.env.pool import WarmEnvPool


class _FakeRunner:
    async def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
    ) -> tuple[int, bytes, bytes]:
        return (0, b"", b"")


@pytest.mark.chaos
@pytest.mark.asyncio
async def test_gui_pool_exhaustion_bounds_idle_and_times_out_when_stalled() -> None:
    """Pool caps idle envs at max_idle, stops excess, and enforces acquire timeout."""
    created = 0

    def _factory(kind: GuiEnvKind) -> LinuxDesktopEnvironment:
        nonlocal created
        created += 1
        return LinuxDesktopEnvironment(runner=_FakeRunner(), env_id=f"env-{created}")

    pool = WarmEnvPool(_factory, max_idle_per_kind=2)
    warmed = await pool.warmup(GuiEnvKind.linux_desktop, count=5)
    assert warmed == 2
    assert pool.idle_count(GuiEnvKind.linux_desktop) == 2

    e1 = await pool.acquire(GuiEnvKind.linux_desktop)
    e2 = await pool.acquire(GuiEnvKind.linux_desktop)
    e3 = await pool.acquire(GuiEnvKind.linux_desktop)
    assert pool.idle_count(GuiEnvKind.linux_desktop) == 0

    await pool.release(e1)
    await pool.release(e2)
    await pool.release(e3)
    assert pool.idle_count(GuiEnvKind.linux_desktop) == 2
    assert e3.is_running is False

    class _StalledEnv(LinuxDesktopEnvironment):
        async def start(self) -> None:
            await asyncio.sleep(1.0)

    stalled_pool = WarmEnvPool(
        lambda _k: _StalledEnv(runner=_FakeRunner()), max_idle_per_kind=1
    )
    with pytest.raises(TimeoutError):
        await stalled_pool.acquire(GuiEnvKind.linux_desktop, timeout_seconds=0.05)

    await pool.shutdown()
    assert pool.idle_count(GuiEnvKind.linux_desktop) == 0
