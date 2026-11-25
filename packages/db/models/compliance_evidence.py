"""Append-only ORM model for tamper-evident compliance evidence records.

Callers: EnterpriseRepository, compliance router, and evidence_worker.
Constraints: Append-only; stores signed_at and SHA-256 hash.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class ComplianceEvidenceModel(UlidPkMixin, CreatedAtMixin, Base):
    """Immutable signed evidence record for SOC 2 / ISO 27001 controls."""

    __tablename__ = "compliance_evidence"
    __table_args__ = (
        Index("ix_compliance_evidence_org_control", "org_id", "control_id"),
    )

    org_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    control_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    evidence_key: Mapped[str] = mapped_column(String(512), nullable=False)
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), nullable=False)


__all__ = ["ComplianceEvidenceModel"]
