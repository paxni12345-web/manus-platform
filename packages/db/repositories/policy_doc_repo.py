"""Async repository for versioned OrgPolicyDocModel and CanaryEventModel.

Callers: API policy_docs router, security telemetry, and unit tests.
Constraints: Strict org_id isolation on every read/activate/rollback/event query.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.security_ext2 import CanaryKind
from packages.db.models.policy_doc import CanaryEventModel, OrgPolicyDocModel
from packages.db.repositories.base import BaseRepo


class PolicyDocRepository(BaseRepo[OrgPolicyDocModel]):
    """Repository managing versioned org policy docs and canary alert events."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, OrgPolicyDocModel)

    async def create_version(
        self,
        *,
        org_id: str,
        source: str,
        created_by: str | None,
        compiled_ref: str = "",
        status: str = "draft",
    ) -> OrgPolicyDocModel:
        """Create the next monotonic policy doc version for `org_id`."""
        max_stmt = select(func.coalesce(func.max(OrgPolicyDocModel.version), 0)).where(
            OrgPolicyDocModel.org_id == org_id
        )
        current_max = int((await self.session.scalar(max_stmt)) or 0)
        next_version = current_max + 1

        if status == "active":
            await self._archive_active(org_id=org_id)

        doc = OrgPolicyDocModel(
            org_id=org_id,
            version=next_version,
            source=source,
            compiled_ref=compiled_ref,
            status=status,
            created_by=created_by,
        )
        self.session.add(doc)
        await self.session.flush()
        return doc

    async def get_version(
        self, *, org_id: str, version: int
    ) -> OrgPolicyDocModel | None:
        """Fetch a specific policy doc version scoped strictly to `org_id`."""
        stmt = select(OrgPolicyDocModel).where(
            OrgPolicyDocModel.org_id == org_id,
            OrgPolicyDocModel.version == version,
        )
        return await self.session.scalar(stmt)

    async def get_active(self, *, org_id: str) -> OrgPolicyDocModel | None:
        """Fetch the currently active policy doc for `org_id`, if any."""
        stmt = (
            select(OrgPolicyDocModel)
            .where(
                OrgPolicyDocModel.org_id == org_id,
                OrgPolicyDocModel.status == "active",
            )
            .order_by(OrgPolicyDocModel.version.desc())
            .limit(1)
        )
        return await self.session.scalar(stmt)

    async def list_versions(
        self, *, org_id: str, limit: int = 50
    ) -> list[OrgPolicyDocModel]:
        """List policy doc versions for `org_id` in descending version order."""
        stmt = (
            select(OrgPolicyDocModel)
            .where(OrgPolicyDocModel.org_id == org_id)
            .order_by(OrgPolicyDocModel.version.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def activate_version(self, *, org_id: str, version: int) -> OrgPolicyDocModel:
        """Set an existing version in `org_id` as active, archiving prior active."""
        doc = await self.get_version(org_id=org_id, version=version)
        if doc is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"Policy version {version} not found for organization",
            )
        await self._archive_active(org_id=org_id)
        doc.status = "active"
        await self.session.flush()
        return doc

    async def rollback(
        self,
        *,
        org_id: str,
        target_version: int,
        created_by: str | None,
    ) -> OrgPolicyDocModel:
        """Create a new active version from `target_version` within `org_id`."""
        target = await self.get_version(org_id=org_id, version=target_version)
        if target is None:
            raise AppError(
                ErrorCode.NOT_FOUND_TASK,
                f"Policy version {target_version} not found for organization",
            )
        return await self.create_version(
            org_id=org_id,
            source=target.source,
            compiled_ref=target.compiled_ref,
            created_by=created_by,
            status="active",
        )

    async def record_canary_event(
        self,
        *,
        org_id: str,
        kind: CanaryKind | str,
        ref_hash: str,
        sink: str = "",
        at: datetime | None = None,
    ) -> CanaryEventModel:
        """Persist a canary access/exfiltration alert scoped to `org_id`."""
        kind_val = kind.value if isinstance(kind, CanaryKind) else str(kind)
        event = CanaryEventModel(
            org_id=org_id,
            kind=kind_val,
            ref_hash=ref_hash,
            sink=sink,
            at=at or utc_now(),
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def list_canary_events(
        self, *, org_id: str, limit: int = 50
    ) -> list[CanaryEventModel]:
        """List recent canary events for `org_id` ordered newest-first."""
        stmt = (
            select(CanaryEventModel)
            .where(CanaryEventModel.org_id == org_id)
            .order_by(CanaryEventModel.at.desc())
            .limit(limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def _archive_active(self, *, org_id: str) -> None:
        stmt = (
            update(OrgPolicyDocModel)
            .where(
                OrgPolicyDocModel.org_id == org_id,
                OrgPolicyDocModel.status == "active",
            )
            .values(status="archived")
            .execution_options(synchronize_session="fetch")
        )
        await self.session.execute(stmt)


__all__ = ["PolicyDocRepository"]
