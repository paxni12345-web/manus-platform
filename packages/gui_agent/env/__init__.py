"""Sandboxed GUI environment providers, warm pooling, snapshots, and VNC/RDP proxy."""

from __future__ import annotations

from packages.gui_agent.env.android_emulator import (
    AndroidEmulatorConfig,
    AndroidEmulatorEnvironment,
)
from packages.gui_agent.env.base import (
    CommandRunner,
    GuiA11yNode,
    GuiEnvironment,
    GuiScreenshot,
    GuiSnapshot,
    SubprocessCommandRunner,
)
from packages.gui_agent.env.linux_desktop import (
    LinuxDesktopConfig,
    LinuxDesktopEnvironment,
)
from packages.gui_agent.env.pool import WarmEnvPool
from packages.gui_agent.env.remote_desktop_proxy import (
    ProxyConnection,
    ProxyProtocol,
    RemoteDesktopProxy,
    RemoteDesktopToken,
)
from packages.gui_agent.env.snapshot import SnapshotStore
from packages.gui_agent.env.windows_vm import (
    WindowsVmConfig,
    WindowsVmEnvironment,
    WindowsVmMissingImageError,
    WindowsVmProvider,
)

__all__ = [
    "AndroidEmulatorConfig",
    "AndroidEmulatorEnvironment",
    "CommandRunner",
    "GuiA11yNode",
    "GuiEnvironment",
    "GuiScreenshot",
    "GuiSnapshot",
    "LinuxDesktopConfig",
    "LinuxDesktopEnvironment",
    "ProxyConnection",
    "ProxyProtocol",
    "RemoteDesktopProxy",
    "RemoteDesktopToken",
    "SnapshotStore",
    "SubprocessCommandRunner",
    "WarmEnvPool",
    "WindowsVmConfig",
    "WindowsVmEnvironment",
    "WindowsVmMissingImageError",
    "WindowsVmProvider",
]
