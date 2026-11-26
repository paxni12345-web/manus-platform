"""ORM models for versioned MLOps datasets and trajectory lineage membership.

Callers: MLOpsRepository, mlops_worker, consent_sweeper, and Alembic 0024.
Constraints: Tracks dataset_members lineage so deleted/revoked trajectories propagate.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.db.base import (
    JSONB_VARIANT,
    ULID_TYPE,
    Base,
    CreatedAtMixin,
    UlidPkMixin,
)


class DatasetModel(UlidPkMixin, CreatedAtMixin, Base):
    """Versioned dataset assembly metadata and governance recipe."""

    __tablename__ = "datasets"
    __table_args__ = (
        Index("uq_datasets_name_version", "name", "version", unique=True),
    )

    name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    recipe: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    card_key: Mapped[str] = mapped_column(String(512), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by: Mapped[str] = mapped_column(String(128), nullable=False)


class DatasetMemberModel(Base):
    """Join table linking a dataset to its constituent trajectory_index rows."""

    __tablename__ = "dataset_members"
    __table_args__ = (Index("ix_dataset_members_trajectory", "trajectory_id"),)

    dataset_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("datasets.id", ondelete="CASCADE"),
        primary_key=True,
    )
    trajectory_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("trajectory_index.id", ondelete="CASCADE"),
        primary_key=True,
    )
    added_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


__all__ = ["DatasetMemberModel", "DatasetModel"]
