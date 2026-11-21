"""Async repository for MCP server configurations.

Callers: MCP manager, API mcp router, and UnitOfWork.
Constraints: Scoped by (owner_type, owner_id); never stores raw secret values.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.db.models.mcp_server import McpServerModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount


class McpRepository(BaseRepo[McpServerModel]):
    """Repository managing user and organization MCP server registrations."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, McpServerModel)

    async def create(
        self,
        *,
        owner_type: str,
        owner_id: str,
        name: str,
        transport: str,
        config: dict[str, Any],
        allowed_tools: Sequence[str] = (),
        enabled: bool = True,
        server_id: str | None = None,
    ) -> McpServerModel:
        """Persist a new MCP server configuration."""
        record = McpServerModel(
            id=server_id or new_ulid(),
            owner_type=owner_type,
            owner_id=owner_id,
            name=name.strip(),
            transport=transport,
            config=dict(config),
            allowed_tools=list(allowed_tools),
            enabled=enabled,
        )
        return await self.add(record)

    async def list_by_owner(
        self, owner_type: str, owner_id: str
    ) -> list[McpServerModel]:
        """List all MCP servers configured for an owner."""
        stmt = (
            select(McpServerModel)
            .where(
                McpServerModel.owner_type == owner_type,
                McpServerModel.owner_id == owner_id,
            )
            .order_by(McpServerModel.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def list_enabled(
        self, owner_type: str, owner_id: str
    ) -> list[McpServerModel]:
        """List only enabled MCP servers for an owner."""
        stmt = (
            select(McpServerModel)
            .where(
                McpServerModel.owner_type == owner_type,
                McpServerModel.owner_id == owner_id,
                McpServerModel.enabled.is_(True),
            )
            .order_by(McpServerModel.created_at.desc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def update_server(
        self,
        server_id: str,
        *,
        owner_type: str,
        owner_id: str,
        name: str | None = None,
        config: dict[str, Any] | None = None,
        allowed_tools: Sequence[str] | None = None,
        enabled: bool | None = None,
    ) -> bool:
        """Update mutable fields of an owner-scoped MCP server."""
        values: dict[str, Any] = {}
        if name is not None:
            values["name"] = name.strip()
        if config is not None:
            values["config"] = dict(config)
        if allowed_tools is not None:
            values["allowed_tools"] = list(allowed_tools)
        if enabled is not None:
            values["enabled"] = enabled
        if not values:
            return False
        stmt = (
            update(McpServerModel)
            .where(
                McpServerModel.id == server_id,
                McpServerModel.owner_type == owner_type,
                McpServerModel.owner_id == owner_id,
            )
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))

    async def delete_server(
        self, server_id: str, *, owner_type: str, owner_id: str
    ) -> bool:
        """Delete an MCP server scoped to its owner."""
        stmt = delete(McpServerModel).where(
            McpServerModel.id == server_id,
            McpServerModel.owner_type == owner_type,
            McpServerModel.owner_id == owner_id,
        )
        return bool(cursor_rowcount(await self.session.execute(stmt)))


__all__ = ["McpRepository"]
