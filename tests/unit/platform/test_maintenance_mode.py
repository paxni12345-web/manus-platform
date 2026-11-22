"""Unit tests for `packages.platform.maintenance_mode`."""

from __future__ import annotations

import pytest

from packages.platform.maintenance_mode import MaintenanceMode


@pytest.mark.asyncio
async def test_maintenance_mode_toggle_and_message() -> None:
    mm = MaintenanceMode()
    assert await mm.is_enabled() is False
    await mm.set_enabled(True, message="DB upgrade in progress")
    state = await mm.get_state()
    assert state.enabled is True
    assert state.message == "DB upgrade in progress"
