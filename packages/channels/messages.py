"""Normalized inbound and outbound channel message contracts.

Callers: packages/channels adapters, gateway, inbound/outbound pipelines, worker.
Constraints: Pure Pydantic/dataclass contracts; raw_ref is opaque and never sent to LLM.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from packages.contracts.channels import ChannelKind
from packages.contracts.common import utc_now


class ChannelAttachment(BaseModel):
    """Normalized attachment metadata from an external channel."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    filename: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=3, max_length=128)
    size_bytes: int = Field(ge=0)
    url: str | None = Field(default=None, max_length=2048)


class PostbackAction(BaseModel):
    """Structured callback action from a button or quick-reply interaction."""

    model_config = ConfigDict(extra="forbid")

    action_id: str = Field(min_length=1, max_length=128)
    label: str = Field(min_length=1, max_length=128)
    value: str = Field(default="", max_length=512)


class InboundMessage(BaseModel):
    """Channel-agnostic normalized inbound message."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(min_length=1, max_length=128)
    channel: ChannelKind
    external_user: str = Field(min_length=1, max_length=256)
    thread: str = Field(min_length=1, max_length=256)
    text: str = Field(default="", max_length=16000)
    attachments: list[ChannelAttachment] = Field(default_factory=list, max_length=20)
    postback: PostbackAction | None = None
    ts: datetime = Field(default_factory=utc_now)
    raw_ref: str = Field(default="", max_length=256)
    is_group: bool = False
    is_bot_mentioned: bool = False

    def to_llm_prompt_dict(self) -> dict[str, Any]:
        """Return sanitized dict for agent prompt; excludes raw_ref and PII."""
        return {
            "channel": self.channel.value,
            "thread": self.thread,
            "text": self.text,
            "attachments": [
                {
                    "filename": a.filename,
                    "mime_type": a.mime_type,
                    "size_bytes": a.size_bytes,
                }
                for a in self.attachments
            ],
            "postback": (
                self.postback.model_dump() if self.postback is not None else None
            ),
            "ts": self.ts.isoformat(),
        }


class OutboundBlock(BaseModel):
    """Structured content block in an outbound message."""

    model_config = ConfigDict(extra="forbid")

    kind: str = Field(default="text", pattern=r"^(text|markdown|code|notice)$")
    text: str = Field(min_length=1, max_length=16000)


class OutboundMessage(BaseModel):
    """Channel-agnostic outbound response message."""

    model_config = ConfigDict(extra="forbid")

    channel: ChannelKind
    thread: str = Field(min_length=1, max_length=256)
    blocks: list[OutboundBlock] = Field(default_factory=list, max_length=20)
    actions: list[PostbackAction] = Field(default_factory=list, max_length=10)
    files: list[ChannelAttachment] = Field(default_factory=list, max_length=10)
    reply_to: str | None = Field(default=None, max_length=256)

    def plain_text(self) -> str:
        """Join all block texts with double newlines."""
        return "\n\n".join(b.text for b in self.blocks)


__all__ = [
    "ChannelAttachment",
    "InboundMessage",
    "OutboundBlock",
    "OutboundMessage",
    "PostbackAction",
]
