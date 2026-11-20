"""SQLAlchemy 2.0 DeclarativeBase, naming conventions, column types, and mixins.

Callers: ORM models, repositories, engine, unit_of_work, and Alembic env.
Constraints: Imports only packages.contracts.common, stdlib, and sqlalchemy.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Final

from sqlalchemy import JSON, DateTime, MetaData, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from packages.contracts.common import new_ulid, utc_now

NAMING_CONVENTION: Final[dict[str, str]] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

JSONB_VARIANT = JSON().with_variant(JSONB(), "postgresql")
MONEY_TYPE = Numeric(12, 6)
ULID_TYPE = String(26)


class Base(DeclarativeBase):
    """Base declarative class shared across all ORM models and Alembic metadata."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = {
        dict[str, Any]: JSONB_VARIANT,
        list[Any]: JSONB_VARIANT,
        Decimal: MONEY_TYPE,
        datetime: DateTime(timezone=True),
    }


class UlidPkMixin:
    """Mixin providing a 26-character ULID string primary key."""

    id: Mapped[str] = mapped_column(
        ULID_TYPE,
        primary_key=True,
        default=new_ulid,
    )


class CreatedAtMixin:
    """Mixin providing a timezone-aware UTC created_at column."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        server_default=func.now(),
    )


class TimestampMixin(CreatedAtMixin):
    """Mixin providing timezone-aware UTC created_at and updated_at columns."""

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )


__all__ = [
    "JSONB_VARIANT",
    "MONEY_TYPE",
    "NAMING_CONVENTION",
    "ULID_TYPE",
    "Base",
    "CreatedAtMixin",
    "TimestampMixin",
    "UlidPkMixin",
]
