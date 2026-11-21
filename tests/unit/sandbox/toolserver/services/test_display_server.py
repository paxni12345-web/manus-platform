"""Unit tests for packages/sandbox/toolserver/services/display_server.py."""

from __future__ import annotations

import pytest

from packages.sandbox.toolserver.services.display_server import (
    DisplayConfig,
    DisplayServer,
    DisplayServerError,
)


def test_display_server_dry_run_start_and_missing_binary() -> None:
    """Starts lazily in dry-run mode and raises DisplayServerError if absent."""
    ds = DisplayServer(config=DisplayConfig(display=":42"))
    env = ds.start(dry_run=True)
    assert env == {"DISPLAY": ":42"}
    assert bool(ds.is_running) is True
    ds.stop()
    assert bool(ds.is_running) is False

    ds_no_bin = DisplayServer(_which=lambda _name: None)
    with pytest.raises(DisplayServerError):
        ds_no_bin.start(dry_run=False)
