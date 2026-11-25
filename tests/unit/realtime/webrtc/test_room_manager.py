"""Unit tests for RoomManager lifecycle."""

from __future__ import annotations

import pytest

from packages.realtime.webrtc.room_manager import RoomConfig, RoomManager


def test_room_closes_when_task_ends() -> None:
    mgr = RoomManager(RoomConfig(max_participants=2))
    room = mgr.create_room(task_id="task-99", owner_user_id="u-1")
    mgr.join_room(room.room_id, "u-2")

    with pytest.raises(PermissionError):
        mgr.join_room(room.room_id, "u-3")

    closed = mgr.close_for_task("task-99")
    assert closed == 1
    assert room.closed is True
    with pytest.raises(PermissionError):
        mgr.join_room(room.room_id, "u-1")
