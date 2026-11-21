"""In-process fake Slack Web API server (conversations.history, chat.postMessage)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel


class SlackPostIn(BaseModel):
    """Payload for posting a Slack message."""

    channel: str
    text: str


class FakeSlackState:
    """In-memory Slack channels and posted messages."""

    def __init__(self) -> None:
        self.channels: dict[str, list[dict[str, str]]] = {
            "C_GENERAL": [
                {
                    "ts": "1700000001.0001",
                    "user": "U_ALICE",
                    "text": "Deploy v2.1 finished cleanly.",
                },
                {
                    "ts": "1700000002.0002",
                    "user": "U_BOB",
                    "text": "Need Thai PDF font check before release.",
                },
            ]
        }
        self.posted: list[dict[str, str]] = []


def create_fake_slack_app(
    state: FakeSlackState | None = None,
) -> tuple[FastAPI, FakeSlackState]:
    """Build a FastAPI fake Slack API server."""
    st = state or FakeSlackState()
    app = FastAPI(title="FakeSlack")

    @app.get("/api/conversations.history")
    def history(channel: str = "C_GENERAL") -> dict[str, Any]:
        return {"ok": True, "messages": st.channels.get(channel, [])}

    @app.post("/api/chat.postMessage")
    def post_message(req: SlackPostIn) -> dict[str, Any]:
        msg = {
            "ts": f"170000010{len(st.posted)}.0001",
            "user": "U_BOT",
            "text": req.text,
        }
        st.channels.setdefault(req.channel, []).append(msg)
        st.posted.append({"channel": req.channel, "text": req.text})
        return {"ok": True, "channel": req.channel, "ts": msg["ts"]}

    return app, st
