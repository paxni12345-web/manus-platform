"""Gmail API Pydantic schemas and payload normalizers.

Callers: GmailClient and GmailConnector tool handlers.
Constraints: Pure data models and normalizers; no network I/O.
"""

from __future__ import annotations

import base64
from typing import Any

from pydantic import BaseModel, Field


class GmailMessageSummary(BaseModel):
    """Compact representation of a Gmail message from list/search."""

    id: str
    thread_id: str = ""
    snippet: str = ""


class GmailMessage(BaseModel):
    """Normalized Gmail message with extracted headers and body."""

    id: str
    thread_id: str = ""
    subject: str = ""
    sender: str = ""
    to: str = ""
    date: str = ""
    snippet: str = ""
    body_text: str = ""
    label_ids: list[str] = Field(default_factory=list)


class GmailAttachment(BaseModel):
    """Normalized Gmail attachment metadata and base64url content."""

    attachment_id: str
    message_id: str
    size: int = 0
    data_b64: str = ""


class GmailDraftResult(BaseModel):
    """Result of creating a Gmail draft."""

    id: str
    message_id: str = ""


class GmailSendResult(BaseModel):
    """Result of sending a Gmail message."""

    id: str
    thread_id: str = ""
    label_ids: list[str] = Field(default_factory=list)


def _extract_header(headers: list[dict[str, Any]], name: str) -> str:
    lower = name.lower()
    for item in headers:
        if str(item.get("name", "")).lower() == lower:
            return str(item.get("value", ""))
    return ""


def _decode_b64url(data: str) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii")).decode(
            "utf-8", errors="replace"
        )
    except Exception:
        return ""


def _extract_body(payload: dict[str, Any]) -> str:
    body = payload.get("body")
    if isinstance(body, dict) and body.get("data"):
        return _decode_b64url(str(body["data"]))
    parts = payload.get("parts")
    if isinstance(parts, list):
        for part in parts:
            if isinstance(part, dict) and part.get("mimeType") == "text/plain":
                text = _extract_body(part)
                if text:
                    return text
        for part in parts:
            if isinstance(part, dict):
                text = _extract_body(part)
                if text:
                    return text
    return ""


def normalize_message_summary(raw: dict[str, Any]) -> GmailMessageSummary:
    """Normalize a raw Gmail messages.list item into GmailMessageSummary."""
    return GmailMessageSummary(
        id=str(raw.get("id", "")),
        thread_id=str(raw.get("threadId", "")),
        snippet=str(raw.get("snippet", "")),
    )


def normalize_message(raw: dict[str, Any]) -> GmailMessage:
    """Normalize a raw Gmail messages.get payload into GmailMessage."""
    payload = raw.get("payload")
    payload_dict = payload if isinstance(payload, dict) else {}
    headers_raw = payload_dict.get("headers")
    headers = (
        [h for h in headers_raw if isinstance(h, dict)]
        if isinstance(headers_raw, list)
        else []
    )
    labels_raw = raw.get("labelIds")
    labels = [str(lbl) for lbl in labels_raw] if isinstance(labels_raw, list) else []
    return GmailMessage(
        id=str(raw.get("id", "")),
        thread_id=str(raw.get("threadId", "")),
        subject=_extract_header(headers, "Subject"),
        sender=_extract_header(headers, "From"),
        to=_extract_header(headers, "To"),
        date=_extract_header(headers, "Date"),
        snippet=str(raw.get("snippet", "")),
        body_text=_extract_body(payload_dict),
        label_ids=labels,
    )


def build_rfc2822_raw(*, to: str, subject: str, body: str) -> str:
    """Encode a simple plain-text email into base64url RFC 2822 format."""
    raw_msg = (
        f"To: {to}\r\n"
        f"Subject: {subject}\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n\r\n"
        f"{body}"
    )
    return base64.urlsafe_b64encode(raw_msg.encode("utf-8")).decode("ascii").rstrip("=")


__all__ = [
    "GmailAttachment",
    "GmailDraftResult",
    "GmailMessage",
    "GmailMessageSummary",
    "GmailSendResult",
    "build_rfc2822_raw",
    "normalize_message",
    "normalize_message_summary",
]
