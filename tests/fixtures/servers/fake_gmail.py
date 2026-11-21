"""In-process fake Gmail REST API server (search, read, draft, send, labels)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


class EmailMessage(BaseModel):
    """Fake Gmail message record."""

    id: str
    subject: str
    sender: str
    to: str
    body: str
    labels: list[str] = Field(default_factory=lambda: ["INBOX"])
    attachments: list[str] = Field(default_factory=list)


class SendEmailRequest(BaseModel):
    """Payload for drafting or sending an email."""

    to: str
    subject: str
    body: str


class FakeGmailState:
    """In-memory Gmail mailbox state."""

    def __init__(self) -> None:
        self.messages: list[EmailMessage] = [
            EmailMessage(
                id="msg-1",
                subject="Invoice #INV-2026-01",
                sender="billing@vendor.example",
                to="user@company.example",
                body="Total due: 4500 THB",
                labels=["INBOX", "INVOICE"],
                attachments=["invoice_jan.pdf"],
            ),
            EmailMessage(
                id="msg-2",
                subject="Invoice #INV-2026-02",
                sender="cloud@vendor.example",
                to="user@company.example",
                body="Total due: 1200 THB",
                labels=["INBOX", "INVOICE"],
            ),
        ]
        self.drafts: list[dict[str, Any]] = []
        self.sent: list[dict[str, Any]] = []


def create_fake_gmail_app(
    state: FakeGmailState | None = None,
) -> tuple[FastAPI, FakeGmailState]:
    """Build a FastAPI fake Gmail API server."""
    st = state or FakeGmailState()
    app = FastAPI(title="FakeGmail")

    @app.get("/gmail/v1/messages")
    def search_messages(q: str = "") -> dict[str, Any]:
        ql = q.lower().strip()
        hits = [
            m.model_dump()
            for m in st.messages
            if not ql or ql in m.subject.lower() or ql in m.body.lower()
        ]
        return {"messages": hits, "resultSizeEstimate": len(hits)}

    @app.get("/gmail/v1/messages/{msg_id}")
    def get_message(msg_id: str) -> dict[str, Any]:
        for m in st.messages:
            if m.id == msg_id:
                return m.model_dump()
        raise HTTPException(status_code=404, detail="message_not_found")

    @app.post("/gmail/v1/drafts")
    def create_draft(req: SendEmailRequest) -> dict[str, Any]:
        draft = {"id": f"draft-{len(st.drafts) + 1}", **req.model_dump()}
        st.drafts.append(draft)
        return draft

    @app.post("/gmail/v1/messages/send")
    def send_message(req: SendEmailRequest) -> dict[str, Any]:
        item = {
            "id": f"sent-{len(st.sent) + 1}",
            **req.model_dump(),
            "labelIds": ["SENT"],
        }
        st.sent.append(item)
        return item

    return app, st
