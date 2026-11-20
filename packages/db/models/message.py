"""ORM model for task conversation messages and attachment references.

Callers: message_repo, API task/messages endpoints, and worker history loading.
Constraints: Uses portable JSON/JSONB variant for structured content and attachments.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.message import Role
from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class MessageModel(UlidPkMixin, CreatedAtMixin, Base):
    """Persistent message turn inside a task conversation log."""

    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_task_id_created_at", "task_id", "created_at"),)

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=Role.user.value,
    )
    content: Mapped[Any] = mapped_column(JSONB_VARIANT, nullable=False)
    attachments: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB_VARIANT,
        nullable=False,
        default=list,
    )


__all__ = ["MessageModel"]
