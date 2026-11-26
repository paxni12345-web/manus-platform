"""Unit tests for GuiSessionManager concurrency limits and idle reaping."""

from __future__ import annotations

from datetime import timedelta

import pytest

from packages.contracts.common import new_task_id, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.gui_agent.session_manager import GuiSessionManager


def test_session_manager_enforces_user_limit_and_reaps_idle() -> None:
    manager = GuiSessionManager(
        max_sessions_per_user=2, idle_timeout_seconds=60, max_duration_seconds=300
    )
    now = utc_now()

    s1 = manager.create_session(user_id="u1", task_id=new_task_id(), now=now)
    s2 = manager.create_session(user_id="u1", task_id=new_task_id(), now=now)
    assert len(manager.list_active_for_user("u1")) == 2

    with pytest.raises(AppError) as exc_info:
        manager.create_session(user_id="u1", task_id=new_task_id(), now=now)
    assert exc_info.value.code == ErrorCode.QUOTA_CONCURRENT_LIMIT

    manager.touch(s2.id, now=now + timedelta(seconds=30))
    reaped = manager.reap_expired(now=now + timedelta(seconds=70))
    assert [s.id for s in reaped] == [s1.id]
    assert len(manager.list_active_for_user("u1")) == 1
