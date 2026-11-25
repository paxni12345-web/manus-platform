"""Pydantic DTOs for the Manus / Iris Python SDK."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class SdkModel(BaseModel):
    """Base model permitting forward-compatible fields and dict-like ``get``."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    def get(self, key: str, default: Any = None) -> Any:
        """Return attribute ``key`` if present, else ``default``."""
        return getattr(self, key, default)

    def __getitem__(self, key: str) -> Any:
        if hasattr(self, key):
            return getattr(self, key)
        if self.model_extra and key in self.model_extra:
            return self.model_extra[key]
        raise KeyError(key)


class OkResponse(SdkModel):
    """Generic acknowledgement response."""

    ok: bool = True


class TaskSummary(SdkModel):
    """Compact task item returned in paginated task listings."""

    id: str
    title: str = ""
    mode: str = "fast"
    status: str = "queued"
    spent_usd: Decimal = Decimal(0)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class Task(SdkModel):
    """Task resource returned on create/get."""

    id: str
    title: str = ""
    prompt: str = ""
    mode: str = "fast"
    status: str = "queued"
    spent_usd: Decimal = Decimal(0)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class Message(SdkModel):
    """Conversation message within a task."""

    id: str = ""
    task_id: str = ""
    role: str = "user"
    content: str = ""
    created_at: datetime | None = None


class FileRef(SdkModel):
    """Metadata reference for an uploaded or deliverable file."""

    id: str
    filename: str = ""
    mime: str = "application/octet-stream"
    size_bytes: int = 0
    sha256: str | None = None
    created_at: datetime | None = None


class TaskDetail(SdkModel):
    """Full task detail including messages and deliverable files."""

    task: Task | None = None
    id: str = ""
    status: str = ""
    messages: list[Message] = Field(default_factory=list)
    files: list[FileRef] = Field(default_factory=list)


class TaskPage(SdkModel):
    """Paginated list of tasks."""

    items: list[TaskSummary] = Field(default_factory=list)
    next_cursor: str | None = None
    has_more: bool = False


class SignedUrl(SdkModel):
    """Signed download URL returned by ``/v1/files/{file_id}``."""

    url: str
    expires_at: datetime | None = None


class PresignedUpload(SdkModel):
    """Presigned upload initiation response."""

    file_id: str
    upload_url: str = ""
    headers: dict[str, str] = Field(default_factory=dict)


class Schedule(SdkModel):
    """Cron schedule resource."""

    id: str
    name: str
    cron_expr: str
    timezone: str = "Asia/Bangkok"
    prompt: str = ""
    enabled: bool = True


class ApiKey(SdkModel):
    """Non-secret API key metadata."""

    id: str
    name: str
    prefix: str = ""
    scopes: list[str] = Field(default_factory=list)
    created_at: datetime | None = None
    revoked_at: datetime | None = None


class CreateApiKeyResult(SdkModel):
    """Response when minting a new API key (contains plaintext secret once)."""

    id: str
    name: str = ""
    key: str = ""
    prefix: str = ""
    created_at: datetime | None = None


class TaskEvent(SdkModel):
    """Parsed Server-Sent Event emitted by ``/v1/tasks/{task_id}/events``."""

    id: str | None = None
    event: str = "message"
    data: dict[str, Any] = Field(default_factory=dict)
    raw: str = ""
