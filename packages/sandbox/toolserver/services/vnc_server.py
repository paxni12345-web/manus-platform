"""x11vnc server wrapper defaulting to view-only until takeover is active.

Callers: takeover router, novnc_proxy, and unit tests.
Constraints: View-only by default; control unlocked only when takeover is active.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field


class VncPermissionError(PermissionError):
    """Raised when input/control is attempted while VNC is view-only."""


@dataclass
class VncConfig:
    """Loopback-only x11vnc configuration."""

    display: str = ":99"
    host: str = "127.0.0.1"
    port: int = 5900


@dataclass
class VncServer:
    """Manages x11vnc in view-only mode by default; unlocks only during takeover."""

    config: VncConfig = field(default_factory=VncConfig)
    _which: Callable[[str], str | None] = shutil.which
    _proc: subprocess.Popen[bytes] | None = None
    _running: bool = False
    _view_only: bool = True

    @property
    def is_running(self) -> bool:
        """Return True if VNC server is running."""
        return self._running

    @property
    def view_only(self) -> bool:
        """Return True when VNC rejects client input (default)."""
        return self._view_only

    def build_command(self, *, view_only: bool) -> list[str]:
        """Build x11vnc CLI args bound strictly to loopback."""
        cmd = [
            self._which("x11vnc") or "x11vnc",
            "-display",
            self.config.display,
            "-listen",
            self.config.host,
            "-rfbport",
            str(self.config.port),
            "-forever",
            "-shared",
            "-nopw",
        ]
        if view_only:
            cmd.append("-viewonly")
        return cmd

    def start(self, *, dry_run: bool = False) -> None:
        """Start x11vnc in view-only mode."""
        self._view_only = True
        if self._running:
            return
        if dry_run:
            self._running = True
            return
        if not self._which("x11vnc"):
            raise RuntimeError("x11vnc binary not found")
        self._proc = subprocess.Popen(  # noqa: S603
            self.build_command(view_only=True),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._running = True

    def set_takeover_active(self, active: bool) -> bool:
        """Unlock control when takeover is active; revert to view-only otherwise."""
        self._view_only = not active
        return self._view_only

    def assert_input_allowed(self) -> None:
        """Raise VncPermissionError if currently in view-only mode."""
        if self._view_only:
            raise VncPermissionError("VNC is in view-only mode; takeover not active")

    def stop(self) -> None:
        """Stop VNC process and reset to view-only."""
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
        self._proc = None
        self._running = False
        self._view_only = True
