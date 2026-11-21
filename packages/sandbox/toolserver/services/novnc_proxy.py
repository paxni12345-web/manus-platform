"""Loopback-only websockify/noVNC proxy inside the sandbox.

Callers: takeover router and sandbox startup.
Constraints: MUST bind only to 127.0.0.1 / ::1; rejects external bind addresses.
"""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


class LoopbackOnlyError(ValueError):
    """Raised when attempting to bind noVNC proxy to a non-loopback address."""


@dataclass
class NoVncConfig:
    """Configuration for loopback-only websockify proxy."""

    listen_host: str = "127.0.0.1"
    listen_port: int = 6080
    vnc_host: str = "127.0.0.1"
    vnc_port: int = 5900

    def __post_init__(self) -> None:
        if self.listen_host not in _LOOPBACK_HOSTS:
            raise LoopbackOnlyError(
                f"noVNC proxy must bind to loopback only, got {self.listen_host!r}"
            )


@dataclass
class NoVncProxy:
    """Manages a loopback-only websockify process bridging WS <-> local VNC."""

    config: NoVncConfig = field(default_factory=NoVncConfig)
    _which: Callable[[str], str | None] = shutil.which
    _proc: subprocess.Popen[bytes] | None = None
    _running: bool = False

    @property
    def is_running(self) -> bool:
        """Return True if the proxy is active."""
        return self._running

    @property
    def local_ws_url(self) -> str:
        """Return loopback WebSocket URL reachable only via authenticated gateway."""
        return f"ws://{self.config.listen_host}:{self.config.listen_port}"

    def build_command(self) -> list[str]:
        """Build websockify CLI arguments bound to loopback."""
        return [
            self._which("websockify") or "websockify",
            f"{self.config.listen_host}:{self.config.listen_port}",
            f"{self.config.vnc_host}:{self.config.vnc_port}",
        ]

    def start(self, *, dry_run: bool = False) -> str:
        """Start the loopback websockify proxy."""
        if self._running:
            return self.local_ws_url
        if dry_run:
            self._running = True
            return self.local_ws_url
        if not self._which("websockify"):
            raise RuntimeError("websockify binary not found")
        self._proc = subprocess.Popen(  # noqa: S603
            self.build_command(),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._running = True
        return self.local_ws_url

    def stop(self) -> None:
        """Stop the websockify process."""
        if self._proc is not None and self._proc.poll() is None:
            self._proc.terminate()
        self._proc = None
        self._running = False
