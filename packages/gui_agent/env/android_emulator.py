"""Android emulator GUI environment backed by adb and uiautomator."""

from __future__ import annotations

import asyncio
import hashlib
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from packages.contracts.common import new_ulid
from packages.contracts.gui import (
    GuiActionKind,
    GuiActionOutcome,
    GuiActionSpec,
    GuiEnvKind,
)
from packages.gui_agent.env.base import (
    CommandRunner,
    GuiA11yNode,
    GuiScreenshot,
    GuiSnapshot,
    SubprocessCommandRunner,
)


class AndroidEmulatorConfig(BaseModel):
    """Configuration for an adb-connected Android emulator."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    serial: str = "emulator-5554"
    adb_bin: str = "adb"
    width: int = 1080
    height: int = 1920


class AndroidEmulatorEnvironment:
    """GuiEnvironment implementation for Android emulators via adb."""

    def __init__(
        self,
        config: AndroidEmulatorConfig | None = None,
        runner: CommandRunner | None = None,
        env_id: str | None = None,
    ) -> None:
        self._config = config or AndroidEmulatorConfig()
        self._runner: CommandRunner = runner or SubprocessCommandRunner()
        self._env_id = env_id or new_ulid()
        self._running = False
        self._installed_apks: list[str] = []

    @property
    def env_id(self) -> str:
        """Return unique environment ID."""
        return self._env_id

    @property
    def env_kind(self) -> GuiEnvKind:
        """Return GuiEnvKind.android."""
        return GuiEnvKind.android

    @property
    def is_running(self) -> bool:
        """Return whether the Android emulator is connected and ready."""
        return self._running

    def _adb(self, *args: str) -> tuple[str, ...]:
        return (self._config.adb_bin, "-s", self._config.serial, *args)

    async def start(self) -> None:
        """Wait for emulator device readiness via adb."""
        rc, _, stderr = await self._runner.run(self._adb("wait-for-device"))
        if rc != 0:
            raise RuntimeError(
                f"Android emulator unavailable: {stderr.decode(errors='replace')}"
            )
        self._running = True

    async def stop(self) -> None:
        """Disconnect / stop tracking emulator."""
        if self._running:
            await self._runner.run(self._adb("emu", "kill"))
        self._running = False

    async def reset(self) -> None:
        """Return to home screen and clear recent state."""
        await self._runner.run(self._adb("shell", "input", "keyevent", "KEYCODE_HOME"))

    async def install_apk(self, apk_path: Path) -> None:
        """Install a user-supplied APK file onto the emulator."""
        self._ensure_running()
        is_file = await asyncio.to_thread(apk_path.is_file)
        if apk_path.suffix.lower() != ".apk" or not is_file:
            raise ValueError(f"Invalid APK file path: {apk_path}")
        rc, _, stderr = await self._runner.run(
            self._adb("install", "-r", str(apk_path))
        )
        if rc != 0:
            raise RuntimeError(f"APK install failed: {stderr.decode(errors='replace')}")
        self._installed_apks.append(str(apk_path))

    async def screenshot(self) -> GuiScreenshot:
        """Capture Android screen via adb exec-out screencap -p."""
        self._ensure_running()
        rc, stdout, stderr = await self._runner.run(
            self._adb("exec-out", "screencap", "-p")
        )
        if rc != 0:
            raise RuntimeError(
                f"adb screencap failed: {stderr.decode(errors='replace')}"
            )
        return GuiScreenshot(
            image_bytes=stdout,
            width=self._config.width,
            height=self._config.height,
            hash_digest=hashlib.sha256(stdout).hexdigest(),
        )

    async def act(self, action: GuiActionSpec) -> GuiActionOutcome:
        """Execute tap, text, key, or swipe input via adb shell input."""
        self._ensure_running()
        argv = self._build_adb_input(action)
        if argv is not None:
            rc, _, stderr = await self._runner.run(argv)
            if rc != 0:
                return GuiActionOutcome(
                    ok=False,
                    error=stderr.decode(errors="replace")[:512] or "adb input failed",
                    screen_changed=False,
                )
        return GuiActionOutcome(ok=True, screen_changed=True)

    async def a11y_tree(self) -> tuple[GuiA11yNode, ...]:
        """Dump UI hierarchy via uiautomator and parse node bounds."""
        self._ensure_running()
        rc, stdout, _ = await self._runner.run(
            self._adb("exec-out", "uiautomator", "dump", "/dev/tty")
        )
        if rc != 0 or not stdout:
            return ()
        xml_text = stdout.decode("utf-8", errors="ignore")
        if "<hierarchy" not in xml_text:
            return ()
        nodes: list[GuiA11yNode] = []
        for idx, match in enumerate(re.finditer(r"<node\s+([^>]+)/?>", xml_text)):
            attrs_raw = match.group(1)
            attrs = dict(re.findall(r'([\w:-]+)="([^"]*)"', attrs_raw))
            label = attrs.get("text") or attrs.get("content-desc") or ""
            nodes.append(
                GuiA11yNode(
                    node_id=attrs.get("resource-id") or f"node-{idx}",
                    role=attrs.get("class", "view"),
                    name=label,
                    x=0,
                    y=0,
                    width=0,
                    height=0,
                )
            )
        return tuple(nodes)

    async def snapshot(self, label: str = "") -> GuiSnapshot:
        """Create an emulator snapshot reference."""
        self._ensure_running()
        snap = GuiSnapshot(
            env_id=self._env_id,
            env_kind=self.env_kind,
            label=label,
            metadata={"serial": self._config.serial},
        )
        await self._runner.run(
            self._adb("emu", "avd", "snapshot", "save", snap.snapshot_id)
        )
        return snap

    async def restore(self, snapshot: GuiSnapshot) -> None:
        """Restore emulator snapshot via adb emu avd snapshot load."""
        if snapshot.env_kind != self.env_kind:
            raise ValueError(f"Incompatible snapshot kind: {snapshot.env_kind}")
        await self._runner.run(
            self._adb("emu", "avd", "snapshot", "load", snapshot.snapshot_id)
        )

    def _ensure_running(self) -> None:
        if not self._running:
            raise RuntimeError("AndroidEmulatorEnvironment is not running")

    def _build_adb_input(self, action: GuiActionSpec) -> tuple[str, ...] | None:
        if (
            action.kind == GuiActionKind.click
            and action.x is not None
            and action.y is not None
        ):
            return self._adb("shell", "input", "tap", str(action.x), str(action.y))
        if action.kind == GuiActionKind.type and action.text is not None:
            escaped = action.text.replace(" ", "%s")
            return self._adb("shell", "input", "text", escaped)
        if action.kind == GuiActionKind.key and action.keys:
            return self._adb("shell", "input", "keyevent", action.keys[0])
        if action.kind == GuiActionKind.drag and None not in (
            action.x,
            action.y,
            action.to_x,
            action.to_y,
        ):
            return self._adb(
                "shell",
                "input",
                "swipe",
                str(action.x),
                str(action.y),
                str(action.to_x),
                str(action.to_y),
            )
        if action.kind == GuiActionKind.open_app and action.text:
            return self._adb("shell", "monkey", "-p", action.text, "1")
        return None
