"""Unit tests for AndroidEmulatorEnvironment."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.env.android_emulator import (
    AndroidEmulatorConfig,
    AndroidEmulatorEnvironment,
)


class _AdbRunner:
    def __init__(self) -> None:
        self.commands: list[tuple[str, ...]] = []

    async def run(
        self, argv: Sequence[str], *, env: Mapping[str, str] | None = None
    ) -> tuple[int, bytes, bytes]:
        self.commands.append(tuple(argv))
        if "screencap" in argv:
            return (0, b"ANDROID_PNG", b"")
        if "uiautomator" in argv:
            xml = (
                '<hierarchy><node resource-id="btn1" '
                'class="android.widget.Button" text="OK"/></hierarchy>'
            )
            return (0, xml.encode("utf-8"), b"")
        return (0, b"", b"")


async def test_android_tap_type_and_install_apk(tmp_path: Path) -> None:
    runner = _AdbRunner()
    env = AndroidEmulatorEnvironment(
        config=AndroidEmulatorConfig(serial="emulator-5554"),
        runner=runner,
    )
    await env.start()

    tap_res = await env.act(GuiActionSpec(kind=GuiActionKind.click, x=200, y=400))
    assert tap_res.ok is True
    assert (
        "adb",
        "-s",
        "emulator-5554",
        "shell",
        "input",
        "tap",
        "200",
        "400",
    ) in runner.commands

    type_res = await env.act(GuiActionSpec(kind=GuiActionKind.type, text="hello world"))
    assert type_res.ok is True
    assert (
        "adb",
        "-s",
        "emulator-5554",
        "shell",
        "input",
        "text",
        "hello%sworld",
    ) in runner.commands

    apk = tmp_path / "sample.apk"
    apk.write_bytes(b"PK\x03\x04")
    await env.install_apk(apk)
    assert ("adb", "-s", "emulator-5554", "install", "-r", str(apk)) in runner.commands

    nodes = await env.a11y_tree()
    assert len(nodes) == 1
    assert nodes[0].name == "OK"

    await env.stop()
