"""Sandboxed Linux desktop environment (Xvfb + XFCE + VNC/noVNC + AT-SPI)."""

from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict, Field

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


class LinuxDesktopConfig(BaseModel):
    """Configuration for a sandboxed Xvfb/XFCE/VNC Linux desktop."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    display: str = ":99"
    width: int = Field(default=1280, ge=320, le=7680)
    height: int = Field(default=720, ge=240, le=4320)
    vnc_port: int = Field(default=5900, ge=1024, le=65535)
    novnc_port: int = Field(default=6080, ge=1024, le=65535)


class LinuxDesktopEnvironment:
    """GuiEnvironment implementation backed by Xvfb, XFCE, VNC, and AT-SPI."""

    def __init__(
        self,
        config: LinuxDesktopConfig | None = None,
        runner: CommandRunner | None = None,
        env_id: str | None = None,
    ) -> None:
        self._config = config or LinuxDesktopConfig()
        self._runner: CommandRunner = runner or SubprocessCommandRunner()
        self._env_id = env_id or new_ulid()
        self._running = False
        self._open_apps: list[str] = []

    @property
    def env_id(self) -> str:
        """Return unique environment ID."""
        return self._env_id

    @property
    def env_kind(self) -> GuiEnvKind:
        """Return GuiEnvKind.linux_desktop."""
        return GuiEnvKind.linux_desktop

    @property
    def is_running(self) -> bool:
        """Return whether the virtual display and desktop are running."""
        return self._running

    async def start(self) -> None:
        """Start Xvfb, XFCE session, and VNC/noVNC bridge."""
        env = {"DISPLAY": self._config.display}
        geom = f"{self._config.width}x{self._config.height}x24"
        await self._runner.run(
            ("Xvfb", self._config.display, "-screen", "0", geom), env=env
        )
        await self._runner.run(("xfce4-session",), env=env)
        await self._runner.run(
            (
                "x11vnc",
                "-display",
                self._config.display,
                "-rfbport",
                str(self._config.vnc_port),
            ),
            env=env,
        )
        self._running = True

    async def stop(self) -> None:
        """Stop desktop processes and mark environment stopped."""
        if self._running:
            await self._runner.run(("pkill", "-f", f"Xvfb {self._config.display}"))
        self._open_apps.clear()
        self._running = False

    async def reset(self) -> None:
        """Close open applications and reset desktop state for pool reuse."""
        self._open_apps.clear()
        await self._runner.run(
            ("wmctrl", "-c", ":ACTIVE:"), env={"DISPLAY": self._config.display}
        )

    async def screenshot(self) -> GuiScreenshot:
        """Capture desktop framebuffer via import/scrot."""
        self._ensure_running()
        rc, stdout, stderr = await self._runner.run(
            ("import", "-window", "root", "png:-"),
            env={"DISPLAY": self._config.display},
        )
        if rc != 0:
            raise RuntimeError(f"Screenshot failed: {stderr.decode(errors='replace')}")
        digest = hashlib.sha256(stdout).hexdigest()
        return GuiScreenshot(
            image_bytes=stdout,
            width=self._config.width,
            height=self._config.height,
            hash_digest=digest,
        )

    async def act(self, action: GuiActionSpec) -> GuiActionOutcome:
        """Execute a GUI action on the virtual X11 desktop."""
        self._ensure_running()
        env = {"DISPLAY": self._config.display}
        argv = self._build_action_argv(action)
        if argv is not None:
            rc, _, stderr = await self._runner.run(argv, env=env)
            if rc != 0:
                return GuiActionOutcome(
                    ok=False,
                    error=stderr.decode(errors="replace")[:512] or "xdotool failed",
                    screen_changed=False,
                )
        if action.kind == GuiActionKind.open_app and action.text:
            self._open_apps.append(action.text)
        return GuiActionOutcome(ok=True, screen_changed=True)

    async def a11y_tree(self) -> tuple[GuiA11yNode, ...]:
        """Query AT-SPI accessibility tree as JSON nodes."""
        self._ensure_running()
        rc, stdout, _ = await self._runner.run(
            ("atspi-dump", "--display", self._config.display),
            env={"DISPLAY": self._config.display},
        )
        if rc != 0 or not stdout:
            return ()
        raw = json.loads(stdout.decode("utf-8"))
        return tuple(GuiA11yNode.model_validate(item) for item in raw)

    async def snapshot(self, label: str = "") -> GuiSnapshot:
        """Snapshot current open apps and display configuration."""
        self._ensure_running()
        return GuiSnapshot(
            env_id=self._env_id,
            env_kind=self.env_kind,
            label=label,
            metadata={"open_apps": ",".join(self._open_apps)},
        )

    async def restore(self, snapshot: GuiSnapshot) -> None:
        """Restore open apps state from snapshot metadata."""
        if snapshot.env_kind != self.env_kind:
            raise ValueError(f"Incompatible snapshot kind: {snapshot.env_kind}")
        apps_raw = snapshot.metadata.get("open_apps", "")
        self._open_apps = [a for a in apps_raw.split(",") if a]

    def _ensure_running(self) -> None:
        if not self._running:
            raise RuntimeError("LinuxDesktopEnvironment is not running")

    def _build_action_argv(self, action: GuiActionSpec) -> tuple[str, ...] | None:
        if (
            action.kind == GuiActionKind.click
            and action.x is not None
            and action.y is not None
        ):
            return ("xdotool", "mousemove", str(action.x), str(action.y), "click", "1")
        if (
            action.kind == GuiActionKind.double_click
            and action.x is not None
            and action.y is not None
        ):
            return (
                "xdotool",
                "mousemove",
                str(action.x),
                str(action.y),
                "click",
                "--repeat",
                "2",
                "1",
            )
        if (
            action.kind == GuiActionKind.right_click
            and action.x is not None
            and action.y is not None
        ):
            return ("xdotool", "mousemove", str(action.x), str(action.y), "click", "3")
        if action.kind == GuiActionKind.type and action.text is not None:
            return ("xdotool", "type", "--delay", "10", action.text)
        if action.kind == GuiActionKind.key and action.keys:
            return ("xdotool", "key", "+".join(action.keys))
        if action.kind == GuiActionKind.scroll:
            btn = "4" if action.direction == "up" else "5"
            return ("xdotool", "click", "--repeat", str(max(1, action.amount)), btn)
        if action.kind == GuiActionKind.open_app and action.text:
            return ("xdg-open", action.text)
        return None
