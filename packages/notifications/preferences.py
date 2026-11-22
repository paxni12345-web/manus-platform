"""User and organization notification preference matrix defaults and merging.

Callers: NotificationService and API notifications router.
Constraints: Org-enforced channel overrides take precedence over user preferences.
"""

from __future__ import annotations

from typing import Any, Final

DEFAULT_NOTIFICATION_MATRIX: Final[dict[str, dict[str, bool]]] = {
    "task_done": {"in_app": True, "email": True, "webpush": True},
    "ask_user": {"in_app": True, "email": True, "webpush": True},
    "approval_needed": {"in_app": True, "email": True, "webpush": True},
    "invite": {"in_app": True, "email": True},
    "weekly_digest": {"email": True},
}


def merge_preferences(
    *,
    user_matrix: dict[str, dict[str, bool]] | None = None,
    org_overrides: dict[str, dict[str, bool]] | None = None,
) -> dict[str, dict[str, bool]]:
    """Merge default, user, and org-enforced matrices (org overrides win)."""
    merged: dict[str, dict[str, bool]] = {
        event: dict(channels) for event, channels in DEFAULT_NOTIFICATION_MATRIX.items()
    }
    for source in (user_matrix or {}, org_overrides or {}):
        for event, channels in source.items():
            target = merged.setdefault(event, {})
            for channel, enabled in channels.items():
                target[channel] = bool(enabled)
    return merged


def is_channel_enabled(
    *,
    event_type: str,
    channel: str,
    user_matrix: dict[str, dict[str, bool]] | None = None,
    org_overrides: dict[str, dict[str, bool]] | None = None,
    extra_prefs: dict[str, Any] | None = None,
) -> bool:
    """Return True if channel is enabled for event_type after org/user merge."""
    merged = merge_preferences(user_matrix=user_matrix, org_overrides=org_overrides)
    return bool(merged.get(event_type, {}).get(channel, False))


__all__ = [
    "DEFAULT_NOTIFICATION_MATRIX",
    "is_channel_enabled",
    "merge_preferences",
]
