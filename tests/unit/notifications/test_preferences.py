"""Unit tests for `packages.notifications.preferences`."""

from __future__ import annotations

from packages.notifications.preferences import is_channel_enabled, merge_preferences


def test_preferences_org_overrides_win_over_user_settings() -> None:
    merged = merge_preferences(
        user_matrix={"task_done": {"email": True, "slack": True}},
        org_overrides={"task_done": {"email": False}},
    )
    assert merged["task_done"]["email"] is False
    assert merged["task_done"]["slack"] is True
    assert (
        is_channel_enabled(
            event_type="task_done",
            channel="email",
            user_matrix={"task_done": {"email": True}},
            org_overrides={"task_done": {"email": False}},
        )
        is False
    )
