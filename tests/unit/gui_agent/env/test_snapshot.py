"""Unit tests for SnapshotStore."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.env.linux_desktop import LinuxDesktopEnvironment
from packages.gui_agent.env.snapshot import SnapshotStore


class _NoopRunner:
    async def run(
        self, argv: Sequence[str], *, env: Mapping[str, str] | None = None
    ) -> tuple[int, bytes, bytes]:
        return (0, b"", b"")


async def test_snapshot_and_restore_preserves_environment_state() -> None:
    env = LinuxDesktopEnvironment(runner=_NoopRunner())
    store = SnapshotStore()
    await env.start()

    await env.act(GuiActionSpec(kind=GuiActionKind.open_app, text="evince"))
    snap = await store.create_snapshot(env, label="before-close")
    assert snap.metadata["open_apps"] == "evince"

    await env.act(GuiActionSpec(kind=GuiActionKind.open_app, text="calculator"))
    snap2 = await env.snapshot("after")
    assert snap2.metadata["open_apps"] == "evince,calculator"

    await store.restore_snapshot(env, snap.snapshot_id)
    restored_snap = await env.snapshot("verify")
    assert restored_snap.metadata["open_apps"] == "evince"
    assert len(store.list_for_env(env.env_id)) == 1
