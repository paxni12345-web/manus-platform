"""Contract tests verifying all GuiEnvironment providers pass the same lifecycle."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from packages.contracts.gui import (
    GuiActionKind,
    GuiActionOutcome,
    GuiActionSpec,
    GuiEnvKind,
)
from packages.gui_agent.env.android_emulator import AndroidEmulatorEnvironment
from packages.gui_agent.env.base import (
    GuiA11yNode,
    GuiEnvironment,
    GuiScreenshot,
    GuiSnapshot,
)
from packages.gui_agent.env.linux_desktop import LinuxDesktopEnvironment
from packages.gui_agent.env.windows_vm import WindowsVmConfig, WindowsVmEnvironment


class _FakeRunner:
    async def run(
        self, argv: Sequence[str], *, env: Mapping[str, str] | None = None
    ) -> tuple[int, bytes, bytes]:
        cmd = " ".join(argv)
        if "import" in cmd or "screencap" in cmd:
            return (0, b"PNGDATA", b"")
        if "atspi-dump" in cmd:
            return (0, json.dumps([]).encode(), b"")
        if "uiautomator" in cmd:
            return (0, b"<hierarchy></hierarchy>", b"")
        return (0, b"", b"")


class _FakeWinProvider:
    async def start_vm(self, config: WindowsVmConfig) -> None:
        return None

    async def stop_vm(self) -> None:
        return None

    async def reset_vm(self) -> None:
        return None

    async def screenshot(self) -> GuiScreenshot:
        return GuiScreenshot(
            image_bytes=b"WIN", width=1280, height=720, hash_digest="abc"
        )

    async def send_action(self, action: GuiActionSpec) -> GuiActionOutcome:
        return GuiActionOutcome(ok=True)

    async def a11y_tree(self) -> tuple[GuiA11yNode, ...]:
        return ()

    async def snapshot(self, label: str = "") -> GuiSnapshot:
        return GuiSnapshot(env_id="win-1", env_kind=GuiEnvKind.windows_vm, label=label)

    async def restore(self, snapshot: GuiSnapshot) -> None:
        return None


async def test_all_providers_pass_gui_environment_contract(tmp_path: Path) -> None:
    img = tmp_path / "win11.qcow2"
    img.write_bytes(b"qcow2")

    envs: list[GuiEnvironment] = [
        LinuxDesktopEnvironment(runner=_FakeRunner()),
        AndroidEmulatorEnvironment(runner=_FakeRunner()),
        WindowsVmEnvironment(
            WindowsVmConfig(image_path=str(img), license_accepted=True),
            provider=_FakeWinProvider(),
        ),
    ]

    for env in envs:
        assert isinstance(env, GuiEnvironment)
        await env.start()
        assert env.is_running is True
        shot = await env.screenshot()
        assert len(shot.image_bytes) > 0
        outcome = await env.act(GuiActionSpec(kind=GuiActionKind.click, x=10, y=20))
        assert outcome.ok is True
        snap = await env.snapshot("cp1")
        await env.restore(snap)
        await env.reset()
        await env.stop()
        assert env.is_running is False
