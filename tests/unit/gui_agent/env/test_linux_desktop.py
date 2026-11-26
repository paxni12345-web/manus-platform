"""Unit tests for LinuxDesktopEnvironment."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from packages.contracts.gui import GuiActionKind, GuiActionSpec
from packages.gui_agent.env.linux_desktop import (
    LinuxDesktopConfig,
    LinuxDesktopEnvironment,
)


class _RecordingRunner:
    def __init__(self) -> None:
        self.commands: list[tuple[str, ...]] = []

    async def run(
        self, argv: Sequence[str], *, env: Mapping[str, str] | None = None
    ) -> tuple[int, bytes, bytes]:
        self.commands.append(tuple(argv))
        if argv[0] == "import":
            return (0, b"\x89PNG\r\n", b"")
        if argv[0] == "atspi-dump":
            nodes = [
                {
                    "node_id": "n1",
                    "role": "push-button",
                    "name": "Save",
                    "x": 10,
                    "y": 20,
                    "width": 80,
                    "height": 30,
                }
            ]
            return (0, json.dumps(nodes).encode("utf-8"), b"")
        return (0, b"", b"")


async def test_linux_desktop_opens_app_and_captures_screenshot() -> None:
    runner = _RecordingRunner()
    env = LinuxDesktopEnvironment(
        config=LinuxDesktopConfig(display=":42", width=1024, height=768),
        runner=runner,
    )
    await env.start()
    assert env.is_running is True

    open_res = await env.act(
        GuiActionSpec(kind=GuiActionKind.open_app, text="libreoffice")
    )
    assert open_res.ok is True
    assert ("xdg-open", "libreoffice") in runner.commands

    shot = await env.screenshot()
    assert shot.width == 1024
    assert shot.height == 768
    assert shot.image_bytes == b"\x89PNG\r\n"

    nodes = await env.a11y_tree()
    assert len(nodes) == 1
    assert nodes[0].name == "Save"

    await env.stop()
    assert env.is_running is False
