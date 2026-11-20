"""Async repository for human-in-the-loop approval gates and TTL expiry.

Callers: Approval tool gate, task resume/messages endpoint, expiry reaper.
Constraints: Atomic CAS resolution; repeated resolves remain strictly idempotent.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.tool import RiskLevel
from packages.db.models import ApprovalModel
from packages.db.repositories.base import BaseRepo, cursor_rowcount, ensure_utc


class ApprovalRepository(BaseRepo[ApprovalModel]):
    """Repository managing approval request creation, resolution, and expiry."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, ApprovalModel)

    async def create(
        self,
        *,
        task_id: str,
        action: str,
        expires_at: datetime,
        step_id: str | None = None,
        risk: RiskLevel = RiskLevel.high,
        approval_id: str | None = None,
    ) -> ApprovalModel:
        """Create a pending human approval gate with normalized UTC expiry."""
        record = ApprovalModel(
            id=approval_id or new_ulid(),
            task_id=task_id,
            step_id=step_id,
            action=action,
            risk=risk.value,
            status="pending",
            expires_at=ensure_utc(expires_at),
        )
        return await self.add(record)

    async def resolve(
        self,
        approval_id: str,
        *,
        approved: bool,
        resolved_by: str,
        now: datetime | None = None,
    ) -> ApprovalModel:
        """Atomically resolve a pending non-expired approval, or return existing."""
        current = ensure_utc(now) if now is not None else utc_now()
        target_status = "approved" if approved else "denied"

        stmt = (
            update(ApprovalModel)
            .where(
                ApprovalModel.id == approval_id,
                ApprovalModel.status == "pending",
                ApprovalModel.expires_at > current,
            )
            .values(
                status=target_status,
                resolved_by=resolved_by,
                resolved_at=current,
            )
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        if cursor_rowcount(result):
            resolved = await self.session.scalar(
                select(ApprovalModel)
                .where(ApprovalModel.id == approval_id)
                .execution_options(populate_existing=True)
            )
            if resolved is None:
                raise AppError(
                    ErrorCode.INTERNAL_ERROR,
                    f"Approval {approval_id!r} vanished after update",
                )
            return resolved

        existing = await self.session.scalar(
            select(ApprovalModel)
            .where(ApprovalModel.id == approval_id)
            .execution_options(populate_existing=True)
        )
        if existing is None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                f"Approval {approval_id!r} not found",
            )

        if existing.status == "pending" and ensure_utc(existing.expires_at) <= current:
            await self.session.execute(
                update(ApprovalModel)
                .where(
                    ApprovalModel.id == approval_id,
                    ApprovalModel.status == "pending",
                )
                .values(status="expired")
                .execution_options(synchronize_session=False)
            )
            expired = await self.session.scalar(
                select(ApprovalModel)
                .where(ApprovalModel.id == approval_id)
                .execution_options(populate_existing=True)
            )
            if expired is not None:
                return expired

        return existing

    async def expire_due(self, *, now: datetime | None = None) -> int:
        """Atomically mark all overdue pending approvals as expired."""
        current = ensure_utc(now) if now is not None else utc_now()
        stmt = (
            update(ApprovalModel)
            .where(
                ApprovalModel.status == "pending",
                ApprovalModel.expires_at <= current,
            )
            .values(status="expired")
            .execution_options(synchronize_session=False)
        )
        result = await self.session.execute(stmt)
        return cursor_rowcount(result)

    async def list_pending_for_task(self, task_id: str) -> list[ApprovalModel]:
        """List pending approvals for task_id ordered oldest-first."""
        stmt = (
            select(ApprovalModel)
            .where(
                ApprovalModel.task_id == task_id,
                ApprovalModel.status == "pending",
            )
            .order_by(ApprovalModel.created_at.asc(), ApprovalModel.id.asc())
        )
        return list((await self.session.scalars(stmt)).all())

    async def get_pending_for_task(self, task_id: str) -> ApprovalModel | None:
        """Return the earliest still-pending approval for task_id, if any."""
        stmt = (
            select(ApprovalModel)
            .where(
                ApprovalModel.task_id == task_id,
                ApprovalModel.status == "pending",
            )
            .order_by(ApprovalModel.created_at.asc(), ApprovalModel.id.asc())
            .limit(1)
        )
        return await self.session.scalar(stmt)


__all__ = ["ApprovalRepository"]
