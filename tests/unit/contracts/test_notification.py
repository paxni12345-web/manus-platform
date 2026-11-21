"""Unit tests for Notification, NotificationPreference, and DigestSpec.

Target: packages/contracts/notification.py.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from packages.contracts.common import new_user_id
from packages.contracts.notification import (
    DigestSpec,
    Notification,
    NotificationChannel,
    NotificationPreference,
)


def test_notification_requires_non_blank_dedupe_key() -> None:
    """dedupe_key is required and cannot be empty or whitespace."""
    uid = new_user_id()
    notif = Notification(
        user_id=uid,
        channel=NotificationChannel.email,
        template="task_done",
        payload={"task_id": "t1"},
        dedupe_key=" task_done:t1 ",
    )
    assert notif.dedupe_key == "task_done:t1"

    with pytest.raises(ValidationError):
        Notification(
            user_id=uid,
            channel=NotificationChannel.in_app,
            template="task_done",
            dedupe_key="   ",
        )


def test_notification_preference_matrix_and_digest() -> None:
    """NotificationPreference defaults in_app to True and respects overrides."""
    uid = new_user_id()
    pref = NotificationPreference(
        user_id=uid,
        matrix={
            "task_done": {
                NotificationChannel.email: True,
                NotificationChannel.in_app: False,
            }
        },
    )
    assert pref.is_channel_enabled("task_done", NotificationChannel.email) is True
    assert pref.is_channel_enabled("task_done", NotificationChannel.in_app) is False
    assert pref.is_channel_enabled("other_event", NotificationChannel.in_app) is True
    assert pref.is_channel_enabled("other_event", NotificationChannel.slack) is False

    digest = DigestSpec(user_id=uid, frequency="weekly", hour_utc=8)
    assert digest.frequency == "weekly"
