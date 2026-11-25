"""ORM model for asynchronous video timeline render jobs."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import (
    JSONB_VARIANT,
    MONEY_TYPE,
    ULID_TYPE,
    Base,
    TimestampMixin,
    UlidPkMixin,
)


class RenderJobModel(UlidPkMixin, TimestampMixin, Base):
    """Persisted asynchronous video render job with timeline spec and cost."""

    __tablename__ = "render_jobs"

    task_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False, index=True)
    spec: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    output_key: Mapped[str | None] = mapped_column(String(256), nullable=True)
    cost: Mapped[Decimal] = mapped_column(
        MONEY_TYPE, nullable=False, default=Decimal("0.000000")
    )


__all__ = ["RenderJobModel"]
