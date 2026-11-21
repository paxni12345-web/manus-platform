"""ORM model for user and organization MCP server configurations.

Callers: mcp_repo, MCP manager, and API mcp router.
Constraints: Never stores literal secret values; env_refs only in config JSONB.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Boolean, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from packages.db.base import JSONB_VARIANT, ULID_TYPE, Base, CreatedAtMixin, UlidPkMixin


class McpServerModel(UlidPkMixin, CreatedAtMixin, Base):
    """Configured Model Context Protocol server owned by a user or organization."""

    __tablename__ = "mcp_servers"
    __table_args__ = (
        Index("ix_mcp_servers_owner", "owner_type", "owner_id", "enabled"),
    )

    owner_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="user", server_default="user"
    )
    owner_id: Mapped[str] = mapped_column(ULID_TYPE, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    transport: Mapped[str] = mapped_column(String(16), nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=dict
    )
    allowed_tools: Mapped[list[str]] = mapped_column(
        JSONB_VARIANT, nullable=False, default=list
    )
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )


__all__ = ["McpServerModel"]
