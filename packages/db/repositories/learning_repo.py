"""Async repository for learning proposals, lineage, and consent policies."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from packages.db.models.learning_proposal import (
    LearningConsentModel,
    LearningLineageModel,
    LearningProposalModel,
)


class LearningRepository:
    """Async CRUD repository scoped by owner with lineage-based forgetting."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_proposal(
        self,
        *,
        owner: str,
        kind: str,
        title: str,
        body_ref: str,
        eval_delta: float = 0.0,
        summary: str = "",
        source_task_ids: list[str] | None = None,
        proposal_id: str | None = None,
    ) -> LearningProposalModel:
        """Create a pending learning proposal and its source task lineage rows."""
        row = LearningProposalModel(
            owner=owner,
            kind=kind,
            title=title,
            body_ref=body_ref,
            summary=summary,
            status="pending",
            eval_delta=eval_delta,
        )
        if proposal_id is not None:
            row.id = proposal_id
        self._session.add(row)
        await self._session.flush()

        for task_id in dict.fromkeys(source_task_ids or []):
            self._session.add(
                LearningLineageModel(
                    proposal_id=row.id,
                    task_id=task_id,
                    flagged_for_forget=False,
                )
            )
        await self._session.flush()
        return row

    async def get_proposal(
        self, proposal_id: str, *, owner: str
    ) -> LearningProposalModel | None:
        stmt = select(LearningProposalModel).where(
            LearningProposalModel.id == proposal_id,
            LearningProposalModel.owner == owner,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_proposals(
        self, *, owner: str, status: str | None = None
    ) -> list[LearningProposalModel]:
        stmt = select(LearningProposalModel).where(LearningProposalModel.owner == owner)
        if status is not None:
            stmt = stmt.where(LearningProposalModel.status == status)
        stmt = stmt.order_by(LearningProposalModel.created_at.desc())
        return list((await self._session.execute(stmt)).scalars().all())

    async def decide_proposal(
        self,
        proposal_id: str,
        *,
        owner: str,
        status: str,
        title: str | None = None,
        summary: str | None = None,
    ) -> LearningProposalModel | None:
        row = await self.get_proposal(proposal_id, owner=owner)
        if row is None:
            return None
        row.status = status
        if title is not None:
            row.title = title
        if summary is not None:
            row.summary = summary
        row.decided_at = datetime.now(UTC)
        await self._session.flush()
        return row

    async def delete_proposal(self, proposal_id: str, *, owner: str) -> bool:
        stmt = delete(LearningProposalModel).where(
            LearningProposalModel.id == proposal_id,
            LearningProposalModel.owner == owner,
        )
        res = await self._session.execute(stmt)
        await self._session.flush()
        return int(getattr(res, "rowcount", 0) or 0) > 0

    async def flag_task_deleted(self, task_id: str) -> list[str]:
        """Flag lineage for `task_id` and mark all derived proposals `forgotten`."""
        stmt = select(LearningLineageModel.proposal_id).where(
            LearningLineageModel.task_id == task_id
        )
        proposal_ids = list((await self._session.execute(stmt)).scalars().all())
        if not proposal_ids:
            return []

        await self._session.execute(
            update(LearningLineageModel)
            .where(LearningLineageModel.task_id == task_id)
            .values(flagged_for_forget=True)
        )
        await self._session.execute(
            update(LearningProposalModel)
            .where(LearningProposalModel.id.in_(proposal_ids))
            .values(status="forgotten", decided_at=datetime.now(UTC))
        )
        await self._session.flush()
        return list(dict.fromkeys(proposal_ids))

    async def get_consent(self, *, owner: str) -> LearningConsentModel | None:
        stmt = select(LearningConsentModel).where(LearningConsentModel.owner == owner)
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def upsert_consent(
        self,
        *,
        owner: str,
        enabled: bool,
        org_id: str | None = None,
        allow_skills: bool = False,
        allow_playbooks: bool = False,
        allow_lessons: bool = False,
        allow_macros: bool = False,
    ) -> LearningConsentModel:
        existing = await self.get_consent(owner=owner)
        if existing is not None:
            existing.enabled = enabled
            existing.org_id = org_id
            existing.allow_skills = allow_skills if enabled else False
            existing.allow_playbooks = allow_playbooks if enabled else False
            existing.allow_lessons = allow_lessons if enabled else False
            existing.allow_macros = allow_macros if enabled else False
            await self._session.flush()
            return existing

        row = LearningConsentModel(
            owner=owner,
            org_id=org_id,
            enabled=enabled,
            allow_skills=allow_skills if enabled else False,
            allow_playbooks=allow_playbooks if enabled else False,
            allow_lessons=allow_lessons if enabled else False,
            allow_macros=allow_macros if enabled else False,
        )
        self._session.add(row)
        await self._session.flush()
        return row


__all__ = ["LearningRepository"]
