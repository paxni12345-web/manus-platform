"""ORM model for reusable parameterized task templates.

Callers: template_repo, templates_seed, and API templates router.
Constraints: visibility in public|org|private; variables stored as JSONB.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class TaskTemplateModel(UlidPkMixin, CreatedAtMixin, Base):
    """Reusable task prompt template with typed variable definitions."""

    __tablename__ = "task_templates"
    __table_args__ = (Index("ix_task_templates_visibility", "visibility", "category"),)

    owner_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="system", server_default="system"
    )
    owner_id: Mapped[str | None] = mapped_column(ULID_TYPE, nullable=True)
    slug: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default=""
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    variables: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=list
    )
    category: Mapped[str] = mapped_column(
        String(64), nullable=False, default="general", server_default="general"
    )
    visibility: Mapped[str] = mapped_column(
        String(16), nullable=False, default="private", server_default="private"
    )


__all__ = ["TaskTemplateModel"]
