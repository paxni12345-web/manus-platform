"""ORM model for envelope-encrypted connector OAuth/API tokens.

Callers: connector_repo, connectors vault, and Alembic migrations.
Constraints: Stores ciphertext + key_id + nonce only; FK cascades from account.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.contracts.common import utc_now
from packages.db.base import ULID_TYPE, Base


class ConnectorTokenModel(Base):
    """Envelope-encrypted credential material for a ConnectorAccountModel."""

    __tablename__ = "connector_tokens"

    account_id: Mapped[str] = mapped_column(
        ULID_TYPE,
        ForeignKey("connector_accounts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    key_id: Mapped[str] = mapped_column(String(64), nullable=False)
    nonce: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    rotated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


__all__ = ["ConnectorTokenModel"]
