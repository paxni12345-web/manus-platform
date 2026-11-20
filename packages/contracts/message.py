"""Conversation message, sender role, and file attachment reference contracts.

Callers: API task/message endpoints, DB message repository, and agent loop history.
Constraints: Pure Pydantic data models; uses common IDs and UTC timestamps.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from packages.contracts.common import FileId, MessageId, TaskId, UtcDateTime


class Role(StrEnum):
    """Participant role in a task conversation log."""

    user = "user"
    assistant = "assistant"
    system = "system"
    tool = "tool"


class AttachmentRef(BaseModel):
    """Metadata reference linking an uploaded or produced file to a message."""

    file_id: FileId
    name: str = Field(min_length=1)
    mime: str = Field(min_length=1)
    size: int = Field(ge=0)


class Message(BaseModel):
    """Persistent task conversation message with optional file attachments."""

    id: MessageId
    task_id: TaskId
    role: Role
    content: str
    attachments: list[AttachmentRef] = Field(default_factory=list)
    created_at: UtcDateTime


__all__ = ["AttachmentRef", "Message", "Role"]
