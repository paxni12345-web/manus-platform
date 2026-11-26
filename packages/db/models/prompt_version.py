"""ORM model for versioned system/task prompts linked to evaluation evidence.

Callers: MLOpsRepository, admin_mlops, and Alembic 0024.
Constraints: Stores object storage refs (body_ref, eval_ref) rather than raw text.
"""

from __future__ import annotations

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import Base, CreatedAtMixin, UlidPkMixin


class PromptVersionModel(UlidPkMixin, CreatedAtMixin, Base):
    """Versioned prompt registry entry with evaluation evidence reference."""

    __tablename__ = "prompt_versions"
    __table_args__ = (
        Index("uq_prompt_versions_name_version", "name", "version", unique=True),
    )

    name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    body_ref: Mapped[str] = mapped_column(String(512), nullable=False)
    eval_ref: Mapped[str] = mapped_column(String(512), nullable=False)
    owner: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="draft", server_default="draft"
    )


__all__ = ["PromptVersionModel"]
