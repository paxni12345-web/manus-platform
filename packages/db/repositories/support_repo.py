"""Async repository for support cases and audited impersonation sessions.

Callers: admin_support API router and support tooling.
Constraints: Every impersonation row MUST have a non-empty reason and future expires_at.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid, utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.db.models.support_case import ImpersonationSessionModel, SupportCaseModel
from packages.db.repositories.base import BaseRepo, ensure_utc, is_postgresql

MAX_IMPERSONATION_TTL = timedelta(hours=4)


class SupportRepository:
    """Async repository for support cases and time-bounded impersonation sessions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def set_rls_context(
        self, org_id: str | None, *, bypass_rls: bool = False
    ) -> None:
        """Bind PG RLS session variables when running against PostgreSQL."""
        if not is_postgresql(self.session):
            return
        for key, val in (
            ("app.current_org_id", org_id or ""),
            ("app.bypass_rls", "true" if bypass_rls else "false"),
        ):
            await self.session.execute(
                text(f"SELECT set_config('{key}', :val, true)"), {"val": val}
            )

    async def create_case(
        self,
        *,
        org_id: str,
        user_id: str,
        subject: str,
        severity: str = "medium",
        assignee: str | None = None,
    ) -> SupportCaseModel:
        """Open a new customer support case."""
        return await BaseRepo(self.session, SupportCaseModel).add(
            SupportCaseModel(
                id=new_ulid(),
                org_id=org_id,
                user_id=user_id,
                subject=subject,
                severity=severity,
                state="open",
                assignee=assignee,
            )
        )

    async def get_case(self, case_id: str) -> SupportCaseModel | None:
        """Fetch a support case by ID."""
        return await BaseRepo(self.session, SupportCaseModel).get(case_id)

    async def list_cases(
        self, *, state: str | None = None, limit: int = 50
    ) -> list[SupportCaseModel]:
        """List support cases optionally filtered by workflow state."""
        stmt = select(SupportCaseModel)
        if state is not None:
            stmt = stmt.where(SupportCaseModel.state == state)
        stmt = stmt.order_by(SupportCaseModel.created_at.desc()).limit(limit)
        res = await self.session.scalars(stmt)
        return list(res.all())

    async def update_case_state(
        self, case_id: str, *, state: str, assignee: str | None = None
    ) -> SupportCaseModel:
        """Update support case state and optional assignee."""
        case = await self.get_case(case_id)
        if case is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Support case not found.")
        case.state = state
        if assignee is not None:
            case.assignee = assignee
        case.updated_at = utc_now()
        await self.session.flush()
        return case

    async def start_impersonation(
        self,
        *,
        case_id: str,
        admin_id: str,
        user_id: str,
        reason: str,
        expires_at: datetime | None,
        consent: bool = True,
    ) -> ImpersonationSessionModel:
        """Create a time-bounded impersonation session with reason & expiry."""
        cleaned_reason = reason.strip()
        if len(cleaned_reason) < 5:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Impersonation reason must be at least 5 characters.",
            )
        if expires_at is None:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Impersonation expires_at is mandatory.",
            )
        now = utc_now()
        exp_utc = ensure_utc(expires_at)
        if exp_utc <= now:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Impersonation expires_at must be in the future.",
            )
        if exp_utc - now > MAX_IMPERSONATION_TTL:
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Impersonation TTL cannot exceed 4 hours.",
            )
        case = await self.get_case(case_id)
        if case is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Support case not found.")
        return await BaseRepo(self.session, ImpersonationSessionModel).add(
            ImpersonationSessionModel(
                id=new_ulid(),
                case_id=case_id,
                admin_id=admin_id,
                user_id=user_id,
                reason=cleaned_reason,
                expires_at=exp_utc,
                consent=consent,
            )
        )

    async def end_impersonation(self, session_id: str) -> ImpersonationSessionModel:
        """Terminate an active impersonation session immediately."""
        imp = await BaseRepo(self.session, ImpersonationSessionModel).get(session_id)
        if imp is None:
            raise AppError(ErrorCode.NOT_FOUND_TASK, "Impersonation session not found.")
        imp.ended_at = utc_now()
        await self.session.flush()
        return imp

    async def list_impersonation_sessions(
        self, case_id: str
    ) -> list[ImpersonationSessionModel]:
        """List impersonation sessions attached to `case_id`."""
        return await BaseRepo(self.session, ImpersonationSessionModel).list(
            ImpersonationSessionModel.case_id == case_id,
            order_by=(ImpersonationSessionModel.created_at.desc(),),
        )


__all__ = ["MAX_IMPERSONATION_TTL", "SupportRepository"]
