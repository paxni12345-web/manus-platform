"""ORM model for reproducible MLOps experiment runs.

Callers: MLOpsRepository, mlops_worker, admin_mlops, and Alembic 0024.
Constraints: Stores params, metrics, artifacts, seed, and git commit SHA.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, Base, CreatedAtMixin, UlidPkMixin


class ExperimentRunModel(UlidPkMixin, CreatedAtMixin, Base):
    """Reproducible experiment run record with parameters, metrics, and artifacts."""

    __tablename__ = "experiment_runs"
    __table_args__ = (Index("ix_experiment_runs_name", "name"),)

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    metrics: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    artifacts: Mapped[list[Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=list
    )
    seed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    commit: Mapped[str] = mapped_column(
        String(64), nullable=False, default="", server_default=""
    )


__all__ = ["ExperimentRunModel"]
