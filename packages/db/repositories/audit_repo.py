"""Append-only async repository for security and administrative audit records.

Callers: Security AuditSink adapter, admin endpoints, auth handlers, UnitOfWork.
Constraints: Strictly append-only; update and delete operations raise AUTH_FORBIDDEN.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, NoReturn

from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import JsonDict, new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models import AuditLogModel
from packages.db.repositories.base import BaseRepo, KeysetPage


class AuditRepository(BaseRepo[AuditLogModel]):
    """Append-only repository implementing AuditSink with actor/target queries."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, AuditLogModel)

    async def append(
        self,
        *,
        actor: str,
        action: str,
        target: str,
        meta: dict[str, Any] | None = None,
        ip: str | None = None,
        created_at: datetime | None = None,
        entry_id: str | None = None,
    ) -> AuditLogModel:
        """Append an immutable audit log entry and flush immediately."""
        entry = AuditLogModel(
            id=entry_id or new_ulid(),
            actor=actor,
            action=action,
            target=target,
            meta=dict(meta or {}),
            ip=ip,
            created_at=created_at or utc_now(),
        )
        return await self.add(entry)

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: JsonDict,
        ip: str | None = None,
    ) -> None:
        """Implement contracts.tool.AuditSink.record via Dependency Inversion."""
        await self.append(
            actor=actor,
            action=action,
            target=target,
            meta=meta,
            ip=ip,
        )

    async def list_by_actor(
        self,
        actor: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ) -> KeysetPage[AuditLogModel]:
        """List audit log records initiated by actor, newest-first."""
        return await self.query(actor=actor, cursor=cursor, limit=limit)

    async def list_by_target(
        self,
        target: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ) -> KeysetPage[AuditLogModel]:
        """List audit log records affecting target, newest-first."""
        return await self.query(target=target, cursor=cursor, limit=limit)

    async def query(
        self,
        *,
        actor: str | None = None,
        action: str | None = None,
        target: str | None = None,
        cursor: str | None = None,
        limit: int = 50,
    ) -> KeysetPage[AuditLogModel]:
        """Query immutable audit entries with optional filters and keyset cursor."""
        criteria: list[Any] = []
        if actor is not None:
            criteria.append(AuditLogModel.actor == actor)
        if action is not None:
            criteria.append(AuditLogModel.action == action)
        if target is not None:
            criteria.append(AuditLogModel.target == target)
        return await self.paginate(
            cursor=cursor,
            limit=limit,
            criteria=criteria,
            order_column=AuditLogModel.created_at,
            id_column=AuditLogModel.id,
            descending=True,
        )

    def update(self, *args: Any, **kwargs: Any) -> NoReturn:
        """Forbid updating audit log records because audit_log is append-only."""
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "audit_log is strictly append-only; updates are forbidden",
        )

    def delete(self, *args: Any, **kwargs: Any) -> NoReturn:
        """Forbid deleting audit log records because audit_log is append-only."""
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "audit_log is strictly append-only; deletes are forbidden",
        )


__all__ = ["AuditRepository"]
