"""ORM models for learning proposals, lineage, and per-owner consent."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, UlidPkMixin


class LearningProposalModel(UlidPkMixin, Base):
    """Persisted learning proposal awaiting or having received user decision."""

    __tablename__ = "learning_proposals"

    owner: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False, default="Proposal")
    body_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    summary: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", index=True
    )
    eval_delta: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class LearningLineageModel(UlidPkMixin, Base):
    """Lineage mapping between a learning proposal and its source task runs."""

    __tablename__ = "learning_lineage"
    __table_args__ = (
        UniqueConstraint(
            "proposal_id", "task_id", name="uq_learning_lineage_proposal_task"
        ),
    )

    proposal_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("learning_proposals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    task_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    flagged_for_forget: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LearningConsentModel(UlidPkMixin, Base):
    """Persisted per-owner learning consent policy (disabled by default)."""

    __tablename__ = "learning_consents"
    __table_args__ = (UniqueConstraint("owner", name="uq_learning_consents_owner"),)

    owner: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    org_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_skills: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_playbooks: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    allow_lessons: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    allow_macros: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


__all__ = [
    "LearningConsentModel",
    "LearningLineageModel",
    "LearningProposalModel",
]
