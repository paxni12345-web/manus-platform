"""Windows VM GUI environment interface backed by an external user-licensed provider."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict

from packages.contracts.common import new_ulid
from packages.contracts.gui import GuiActionOutcome, GuiActionSpec, GuiEnvKind
from packages.gui_agent.env.base import GuiA11yNode, GuiScreenshot, GuiSnapshot


class WindowsVmMissingImageError(RuntimeError):
    """Raised when a Windows VM image or license confirmation is missing."""


class WindowsVmConfig(BaseModel):
    """Configuration for a user-supplied Windows VM image and RDP endpoint."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    image_path: str | None = None
    license_accepted: bool = False
    rdp_host: str = "127.0.0.1"
    rdp_port: int = 3389


@runtime_checkable
class WindowsVmProvider(Protocol):
    """External hypervisor/VM provider interface for Windows GUI automation."""

    async def start_vm(self, config: WindowsVmConfig) -> None:
        """Boot the Windows VM from the user-supplied image."""

    async def stop_vm(self) -> None:
        """Shut down the Windows VM."""

    async def reset_vm(self) -> None:
        """Reset transient desktop state."""

    async def screenshot(self) -> GuiScreenshot:
        """Capture the Windows VM screen."""

    async def send_action(self, action: GuiActionSpec) -> GuiActionOutcome:
        """Forward a GUI action into the Windows VM."""

    async def a11y_tree(self) -> tuple[GuiA11yNode, ...]:
        """Return UI Automation accessibility nodes."""

    async def snapshot(self, label: str = "") -> GuiSnapshot:
        """Create a VM snapshot."""

    async def restore(self, snapshot: GuiSnapshot) -> None:
        """Restore a VM snapshot."""


class WindowsVmEnvironment:
    """GuiEnvironment adapter for user-supplied Windows VMs via WindowsVmProvider."""

    def __init__(
        self,
        config: WindowsVmConfig,
        provider: WindowsVmProvider | None = None,
        env_id: str | None = None,
    ) -> None:
        self._config = config
        self._provider = provider
        self._env_id = env_id or new_ulid()
        self._running = False

    @property
    def env_id(self) -> str:
        """Return unique environment ID."""
        return self._env_id

    @property
    def env_kind(self) -> GuiEnvKind:
        """Return GuiEnvKind.windows_vm."""
        return GuiEnvKind.windows_vm

    @property
    def is_running(self) -> bool:
        """Return whether the Windows VM is running."""
        return self._running

    async def start(self) -> None:
        """Validate user-supplied image & license, then boot via external provider."""
        if not self._config.image_path:
            raise WindowsVmMissingImageError(
                "Windows VM image_path is not configured. Provide a valid "
                "Windows VM disk image (.qcow2/.vhdx) with your own license."
            )
        if not self._config.license_accepted:
            raise WindowsVmMissingImageError(
                "Windows VM license_accepted must be True; users must supply "
                "their own Windows license."
            )
        image_exists = await asyncio.to_thread(Path(self._config.image_path).exists)
        if not image_exists:
            raise WindowsVmMissingImageError(
                f"Windows VM image not found at '{self._config.image_path}'. "
                "Supply an existing licensed Windows VM image."
            )
        if self._provider is None:
            raise RuntimeError("No external WindowsVmProvider configured")
        await self._provider.start_vm(self._config)
        self._running = True

    async def stop(self) -> None:
        """Stop the Windows VM."""
        if self._provider is not None and self._running:
            await self._provider.stop_vm()
        self._running = False

    async def reset(self) -> None:
        """Reset transient Windows VM state."""
        if self._provider is not None and self._running:
            await self._provider.reset_vm()

    async def screenshot(self) -> GuiScreenshot:
        """Capture Windows VM framebuffer."""
        provider = self._require_running_provider()
        return await provider.screenshot()

    async def act(self, action: GuiActionSpec) -> GuiActionOutcome:
        """Execute GUI action in the Windows VM."""
        provider = self._require_running_provider()
        return await provider.send_action(action)

    async def a11y_tree(self) -> tuple[GuiA11yNode, ...]:
        """Query Windows UI Automation tree."""
        provider = self._require_running_provider()
        return await provider.a11y_tree()

    async def snapshot(self, label: str = "") -> GuiSnapshot:
        """Create a VM snapshot."""
        provider = self._require_running_provider()
        return await provider.snapshot(label=label)

    async def restore(self, snapshot: GuiSnapshot) -> None:
        """Restore a VM snapshot."""
        provider = self._require_running_provider()
        await provider.restore(snapshot)

    def _require_running_provider(self) -> WindowsVmProvider:
        if not self._running or self._provider is None:
            raise RuntimeError("WindowsVmEnvironment is not running")
        return self._provider
