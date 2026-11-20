"""Redis Streams queue envelope schema for async task dispatch and recovery.

Callers: API task_queue_publisher, worker stream consumers, DLQ, and idempotency.
Constraints: idempotency_key and trace_id must be non-empty; attempt >= 1.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from packages.contracts.common import JsonDict, TaskId, UtcDateTime


class QueueMessageType(StrEnum):
    """Supported task queue command types."""

    task_run = "task.run"
    task_cancel = "task.cancel"
    task_resume = "task.resume"


class QueueEnvelope(BaseModel):
    """Versioned queue message wrapping task execution or control commands."""

    message_type: QueueMessageType
    task_id: TaskId
    idempotency_key: str = Field(min_length=1)
    attempt: int = Field(default=1, ge=1)
    trace_id: str = Field(min_length=1)
    payload: JsonDict = Field(default_factory=dict)
    enqueued_at: UtcDateTime | None = None

    @field_validator("idempotency_key", "trace_id")
    @classmethod
    def _reject_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Field must not be blank whitespace")
        return value


__all__ = ["QueueEnvelope", "QueueMessageType"]
