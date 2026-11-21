"""Slack Web API Pydantic schemas and normalizers.

Callers: SlackClient and SlackConnector tool handlers.
Constraints: Pure data models and normalizers; no network I/O.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class SlackChannel(BaseModel):
    """Normalized Slack channel summary."""

    id: str
    name: str = ""
    is_private: bool = False
    num_members: int = 0
    topic: str = ""


class SlackMessage(BaseModel):
    """Normalized Slack message or search match."""

    ts: str
    channel: str = ""
    user: str = ""
    text: str = ""
    thread_ts: str = ""


class SlackPostResult(BaseModel):
    """Result of posting or replying to a Slack message."""

    ok: bool = True
    channel: str = ""
    ts: str = ""


def normalize_channel(raw: dict[str, Any]) -> SlackChannel:
    """Normalize a raw Slack channel object into SlackChannel."""
    topic_obj = raw.get("topic")
    topic = (
        str(topic_obj.get("value", ""))
        if isinstance(topic_obj, dict)
        else str(topic_obj or "")
    )
    return SlackChannel(
        id=str(raw.get("id", "")),
        name=str(raw.get("name", "")),
        is_private=bool(raw.get("is_private", False)),
        num_members=int(raw.get("num_members", 0)),
        topic=topic,
    )


def normalize_message(
    raw: dict[str, Any], *, default_channel: str = ""
) -> SlackMessage:
    """Normalize a raw Slack message or search match into SlackMessage."""
    ch = raw.get("channel")
    if isinstance(ch, dict):
        channel_id = str(ch.get("id") or ch.get("name") or default_channel)
    else:
        channel_id = str(ch or default_channel)
    return SlackMessage(
        ts=str(raw.get("ts", "")),
        channel=channel_id,
        user=str(raw.get("user") or raw.get("username") or ""),
        text=str(raw.get("text", "")),
        thread_ts=str(raw.get("thread_ts", "")),
    )


__all__ = [
    "SlackChannel",
    "SlackMessage",
    "SlackPostResult",
    "normalize_channel",
    "normalize_message",
]
