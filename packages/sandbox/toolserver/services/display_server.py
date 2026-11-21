"""Lazy Xvfb + lightweight window manager lifecycle inside the sandbox.

Callers: vnc_server, browser_controller, and toolserver startup.
Constraints: Pure stdlib; never imports packages.db or packages.config.secrets.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field


class DisplayServerError(RuntimeError):
    """Raised when Xvfb or window manager fails to start."""


@dataclass
class DisplayConfig:
    """Display geometry and X11 display number."""

    display: str = ":99"
    width: int = 1280
    height: int = 800
    depth: int = 24
    wm_binary: str = "fluxbox"


@dataclass
class DisplayServer:
    """Manages lazy Xvfb + lightweight WM processes for headed browser sessions."""

    config: DisplayConfig = field(default_factory=DisplayConfig)
    _which: Callable[[str], str | None] = shutil.which
    _xvfb_proc: subprocess.Popen[bytes] | None = None
    _wm_proc: subprocess.Popen[bytes] | None = None
    _running: bool = False

    @property
    def is_running(self) -> bool:
        """Return True if the virtual display is currently active."""
        return self._running

    @property
    def display_env(self) -> dict[str, str]:
        """Return environment variables required for Chromium to attach to Xvfb."""
        return {"DISPLAY": self.config.display}

    def start(self, *, dry_run: bool = False) -> dict[str, str]:
        """Start Xvfb and WM lazily; idempotent if already running."""
        if self._running:
            return self.display_env
        if dry_run:
            self._running = True
            return self.display_env

        xvfb_bin = self._which("Xvfb")
        if not xvfb_bin:
            raise DisplayServerError("Xvfb binary not found in sandbox")

        screen = f"{self.config.width}x{self.config.height}x{self.config.depth}"
        self._xvfb_proc = subprocess.Popen(  # noqa: S603
            [xvfb_bin, self.config.display, "-screen", "0", screen, "-nolisten", "tcp"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wm_bin = self._which(self.config.wm_binary)
        if wm_bin:
            self._wm_proc = subprocess.Popen(  # noqa: S603
                [wm_bin],
                env=self.display_env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        self._running = True
        return self.display_env

    def stop(self) -> None:
        """Terminate WM and Xvfb processes cleanly."""
        for proc in (self._wm_proc, self._xvfb_proc):
            if proc is not None and proc.poll() is None:
                proc.terminate()
        self._wm_proc = None
        self._xvfb_proc = None
        self._running = False
