"""Unit tests for packages/sandbox/toolserver/services/vnc_server.py."""

from __future__ import annotations

import pytest

from packages.sandbox.toolserver.services.vnc_server import (
    VncPermissionError,
    VncServer,
)


def test_vnc_server_defaults_view_only_and_unlocks_on_takeover() -> None:
    """Rejects input in view-only mode; unlocks only while takeover is active."""
    vnc = VncServer()
    vnc.start(dry_run=True)
    assert vnc.view_only is True
    assert "-viewonly" in vnc.build_command(view_only=True)
    with pytest.raises(VncPermissionError):
        vnc.assert_input_allowed()

    vnc.set_takeover_active(True)
    assert bool(vnc.view_only) is False
    vnc.assert_input_allowed()

    vnc.stop()
    assert bool(vnc.view_only) is True
