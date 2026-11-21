"""ORM model for DB-backed runtime feature flags and targeting rules.

Callers: flag_repo, flags_seed, and API status/flags router.
Constraints: All Phase 2 extension flags default to enabled=False.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, Base, TimestampMixin


class FeatureFlagModel(TimestampMixin, Base):
    """Persistent feature flag toggle and optional JSONB targeting rules."""

    __tablename__ = "feature_flags"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    rules: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )


__all__ = ["FeatureFlagModel"]
