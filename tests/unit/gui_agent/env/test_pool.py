"""Unit tests for WarmEnvPool."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from packages.contracts.gui import GuiEnvKind
from packages.gui_agent.env.linux_desktop import LinuxDesktopEnvironment
from packages.gui_agent.env.pool import WarmEnvPool


class _CountingRunner:
    def __init__(self) -> None:
        self.reset_calls = 0

    async def run(
        self, argv: Sequence[str], *, env: Mapping[str, str] | None = None
    ) -> tuple[int, bytes, bytes]:
        if argv and argv[0] == "wmctrl":
            self.reset_calls += 1
        return (0, b"", b"")


async def test_acquire_within_sla_and_release_resets_cleanly() -> None:
    runner = _CountingRunner()
    pool = WarmEnvPool(
        factory=lambda kind: LinuxDesktopEnvironment(runner=runner),
        max_idle_per_kind=2,
    )

    warmed = await pool.warmup(GuiEnvKind.linux_desktop, count=1)
    assert warmed == 1
    assert pool.idle_count(GuiEnvKind.linux_desktop) == 1

    env = await pool.acquire(GuiEnvKind.linux_desktop, timeout_seconds=1.0)
    assert env.is_running is True
    assert pool.idle_count(GuiEnvKind.linux_desktop) == 0

    await pool.release(env)
    assert runner.reset_calls == 1
    assert pool.idle_count(GuiEnvKind.linux_desktop) == 1

    await pool.shutdown()
    assert pool.idle_count(GuiEnvKind.linux_desktop) == 0
