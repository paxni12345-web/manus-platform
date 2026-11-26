"""Unit tests for WindowsVmEnvironment."""

from __future__ import annotations

import pytest

from packages.gui_agent.env.windows_vm import (
    WindowsVmConfig,
    WindowsVmEnvironment,
    WindowsVmMissingImageError,
)


async def test_missing_windows_image_raises_clear_error() -> None:
    env_no_image = WindowsVmEnvironment(
        config=WindowsVmConfig(image_path=None, license_accepted=True)
    )
    with pytest.raises(
        WindowsVmMissingImageError, match="image_path is not configured"
    ):
        await env_no_image.start()

    env_no_license = WindowsVmEnvironment(
        config=WindowsVmConfig(
            image_path="/tmp/nonexistent.qcow2", license_accepted=False
        )
    )
    with pytest.raises(WindowsVmMissingImageError, match="license_accepted"):
        await env_no_license.start()

    env_missing_file = WindowsVmEnvironment(
        config=WindowsVmConfig(
            image_path="/nonexistent/path/win11.qcow2", license_accepted=True
        )
    )
    with pytest.raises(WindowsVmMissingImageError, match="not found"):
        await env_missing_file.start()
