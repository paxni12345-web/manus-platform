"""Shared primitive contract types: ULID IDs, UtcDateTime, Money, and pagination.

Callers: All contract modules, db, security, llm, tools, agent_core, api, and worker.
Constraints: Money uses Decimal (rejects float/bool); datetimes normalize to UTC.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any, Generic, NewType, TypeAlias, TypeVar

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    Field,
)
from pydantic_core import PydanticCustomError
from ulid import ULID

UserId = NewType("UserId", str)
TaskId = NewType("TaskId", str)
MessageId = NewType("MessageId", str)
StepId = NewType("StepId", str)
EventId = NewType("EventId", str)
FileId = NewType("FileId", str)
SandboxId = NewType("SandboxId", str)
ApprovalId = NewType("ApprovalId", str)
ApiKeyId = NewType("ApiKeyId", str)

JsonDict: TypeAlias = dict[str, Any]

T = TypeVar("T")


def new_ulid() -> str:
    """Generate a new 26-character lexicographically sortable ULID string."""
    return str(ULID())


def validate_ulid(value: str) -> str:
    """Validate that a string is a canonical 26-character Crockford Base32 ULID."""
    if len(value) != 26:
        raise ValueError(f"ULID must be 26 characters, got {len(value)}")
    try:
        parsed = ULID.from_str(value)
    except ValueError as exc:
        raise ValueError(f"Invalid ULID: {value!r}") from exc
    return str(parsed)


def is_valid_ulid(value: str) -> bool:
    """Return True if value is a valid 26-character ULID string."""
    try:
        validate_ulid(value)
    except ValueError:
        return False
    return True


UlidStr: TypeAlias = Annotated[str, AfterValidator(validate_ulid)]


def new_user_id() -> UserId:
    """Generate a new typed UserId."""
    return UserId(new_ulid())


def new_task_id() -> TaskId:
    """Generate a new typed TaskId."""
    return TaskId(new_ulid())


def new_message_id() -> MessageId:
    """Generate a new typed MessageId."""
    return MessageId(new_ulid())


def new_step_id() -> StepId:
    """Generate a new typed StepId."""
    return StepId(new_ulid())


def new_event_id() -> EventId:
    """Generate a new typed EventId."""
    return EventId(new_ulid())


def new_file_id() -> FileId:
    """Generate a new typed FileId."""
    return FileId(new_ulid())


def new_sandbox_id() -> SandboxId:
    """Generate a new typed SandboxId."""
    return SandboxId(new_ulid())


def new_approval_id() -> ApprovalId:
    """Generate a new typed ApprovalId."""
    return ApprovalId(new_ulid())


def new_api_key_id() -> ApiKeyId:
    """Generate a new typed ApiKeyId."""
    return ApiKeyId(new_ulid())


def _ensure_utc(value: datetime) -> datetime:
    """Normalize any timezone-aware datetime to UTC."""
    return value.astimezone(UTC)


UtcDateTime: TypeAlias = Annotated[AwareDatetime, AfterValidator(_ensure_utc)]


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(UTC)


def _reject_float_and_bool(value: Any) -> Any:
    """Reject float and bool inputs before Decimal validation to prevent rounding."""
    if isinstance(value, bool | float):
        raise PydanticCustomError(
            "float_rejected",
            "Money must be Decimal, int, or decimal string; float is rejected",
        )
    return value


Money: TypeAlias = Annotated[
    Decimal,
    BeforeValidator(_reject_float_and_bool),
    Field(ge=Decimal(0), max_digits=12, decimal_places=6),
]


class PageParams(BaseModel):
    """Cursor-based keyset pagination query parameters."""

    cursor: str | None = None
    limit: int = Field(default=20, ge=1, le=100)


class Page(BaseModel, Generic[T]):
    """Generic cursor-paginated response envelope."""

    items: list[T]
    next_cursor: str | None = None
    has_more: bool = False


__all__ = [
    "ApiKeyId",
    "ApprovalId",
    "EventId",
    "FileId",
    "JsonDict",
    "MessageId",
    "Money",
    "Page",
    "PageParams",
    "SandboxId",
    "StepId",
    "TaskId",
    "UlidStr",
    "UserId",
    "UtcDateTime",
    "is_valid_ulid",
    "new_api_key_id",
    "new_approval_id",
    "new_event_id",
    "new_file_id",
    "new_message_id",
    "new_sandbox_id",
    "new_step_id",
    "new_task_id",
    "new_ulid",
    "new_user_id",
    "utc_now",
    "validate_ulid",
]
