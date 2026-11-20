"""ORM model for versioned task workspace files, uploads, and deliverables.

Callers: file_repo, API files/uploads endpoints, and finish deliverable validator.
Constraints: UniqueConstraint('task_id', 'path', 'version') and non-negative size.
"""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class FileModel(UlidPkMixin, CreatedAtMixin, Base):
    """Versioned file metadata pointing to object storage keys for task artifacts."""

    __tablename__ = "files"
    __table_args__ = (
        UniqueConstraint(
            "task_id", "path", "version", name="uq_files_task_id_path_version"
        ),
        Index("ix_files_task_id_deliverable", "task_id", "is_deliverable"),
        CheckConstraint("version >= 1", name="ck_files_version_positive"),
        CheckConstraint("size >= 0", name="ck_files_size_non_negative"),
    )

    task_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    path: Mapped[str] = mapped_column(String(1024), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    mime: Mapped[str] = mapped_column(String(255), nullable=False)
    size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    storage_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_deliverable: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )


__all__ = ["FileModel"]
