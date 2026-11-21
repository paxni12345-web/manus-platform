"""Unit tests for packages/orgs/seat_management.py."""

from __future__ import annotations

import pytest

from packages.contracts.errors import AppError, ErrorCode
from packages.orgs.seat_management import SeatManager


def test_seat_limit_enforcement() -> None:
    mgr = SeatManager()
    usage = mgr.ensure_seats_available(
        "free", active_members=2, pending_invitations=0, requested=1
    )
    assert usage.used == 2
    assert usage.available == 1

    with pytest.raises(AppError) as exc_info:
        mgr.ensure_seats_available(
            "free", active_members=2, pending_invitations=1, requested=1
        )
    assert exc_info.value.code == ErrorCode.QUOTA_EXCEEDED
