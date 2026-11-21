"""In-process fake LINE Messaging API server (push and reply messages)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field


class LineMessageIn(BaseModel):
    """Payload for LINE push message."""

    to: str
    messages: list[dict[str, str]] = Field(default_factory=list)


class FakeLineState:
    """In-memory LINE pushed message log."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []


def create_fake_line_app(
    state: FakeLineState | None = None,
) -> tuple[FastAPI, FakeLineState]:
    """Build a FastAPI fake LINE Messaging API server."""
    st = state or FakeLineState()
    app = FastAPI(title="FakeLINE")

    @app.post("/v2/bot/message/push")
    def push_message(req: LineMessageIn) -> dict[str, Any]:
        rec = req.model_dump()
        st.sent.append(rec)
        return {"sentMessages": [{"id": f"line-{len(st.sent)}"}]}

    return app, st
