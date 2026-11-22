"""Unit tests for apps/api/auth/device_flow.py."""

from __future__ import annotations

import pytest

from apps.api.auth.device_flow import DeviceFlowManager
from packages.contracts.errors import AppError


def test_device_flow_start_approve_poll_and_expiry() -> None:
    """Completes device login flow and rejects expired codes."""
    now = [500.0]
    mgr = DeviceFlowManager(ttl_seconds=60, _clock=lambda: now[0])

    rec = mgr.start_flow()
    assert mgr.poll(rec.device_code) is None

    mgr.approve(user_code=rec.user_code, user_id="u1")
    assert mgr.poll(rec.device_code) == "u1"

    rec2 = mgr.start_flow()
    now[0] += 61.0
    with pytest.raises(AppError):
        mgr.poll(rec2.device_code)
