"""Async repository for verification runs, task-scoped listing, and checker stats.

Callers: API verification router, blind verifier persistence, and unit tests.
Constraints: Enforces optional owner_user_id check via TaskModel join; <= 300 LOC.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.contracts.common import new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.verify import AcceptanceCriteria, RepairRound, Verdict
from packages.db.models.task import TaskModel
from packages.db.models.verification_run import VerificationRunModel
from packages.db.repositories.base import BaseRepo


def _to_json_dict(
    value: AcceptanceCriteria | Verdict | dict[str, Any],
) -> dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    return value.model_dump(mode="json")


def _to_json_round(value: RepairRound | dict[str, Any]) -> dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    return value.model_dump(mode="json")


class VerificationRepository(BaseRepo[VerificationRunModel]):
    """Repository managing blind verification run records and checker aggregations."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, VerificationRunModel)

    async def create(
        self,
        *,
        task_id: str,
        criteria: AcceptanceCriteria | dict[str, Any],
        verdict: Verdict | dict[str, Any],
        rounds: Sequence[RepairRound | dict[str, Any]] = (),
        total_cost_usd: Decimal = Decimal("0"),
        run_id: str | None = None,
    ) -> VerificationRunModel:
        """Persist and flush a new VerificationRunModel row."""
        if isinstance(
            cast(object, total_cost_usd), bool | float
        ) or total_cost_usd < Decimal("0"):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "total_cost_usd must be a non-negative Decimal",
            )
        row = VerificationRunModel(
            id=run_id or new_ulid(),
            task_id=task_id,
            criteria=_to_json_dict(criteria),
            verdict=_to_json_dict(verdict),
            rounds=[_to_json_round(r) for r in rounds],
            total_cost_usd=total_cost_usd,
        )
        return await self.add(row)

    async def list_by_task(
        self,
        task_id: str,
        *,
        owner_user_id: str | None = None,
        limit: int = 50,
    ) -> list[VerificationRunModel]:
        """List verification runs for a task newest-first, optionally owner-scoped."""
        stmt = select(VerificationRunModel).where(
            VerificationRunModel.task_id == task_id
        )
        if owner_user_id is not None:
            stmt = stmt.join(
                TaskModel, TaskModel.id == VerificationRunModel.task_id
            ).where(TaskModel.user_id == owner_user_id)
        stmt = stmt.order_by(VerificationRunModel.created_at.desc()).limit(
            max(1, limit)
        )
        return list((await self.session.scalars(stmt)).all())

    async def aggregate_by_checker(
        self,
        *,
        task_id: str | None = None,
        owner_user_id: str | None = None,
    ) -> dict[str, dict[str, int]]:
        """Aggregate pass/fail/uncertain/total counts grouped by checker name."""
        stmt = select(VerificationRunModel.verdict)
        if owner_user_id is not None:
            stmt = stmt.join(
                TaskModel, TaskModel.id == VerificationRunModel.task_id
            ).where(TaskModel.user_id == owner_user_id)
        if task_id is not None:
            stmt = stmt.where(VerificationRunModel.task_id == task_id)

        counts: dict[str, dict[str, int]] = defaultdict(
            lambda: {"pass": 0, "fail": 0, "uncertain": 0, "total": 0}
        )
        for verdict_payload in (await self.session.scalars(stmt)).all():
            if not isinstance(verdict_payload, dict):
                continue
            per_item = verdict_payload.get("per_item", [])
            if not isinstance(per_item, list):
                continue
            for item in per_item:
                if not isinstance(item, dict):
                    continue
                checker = str(item.get("checker") or "unknown")
                outcome = str(item.get("outcome") or "uncertain")
                bucket = counts[checker]
                bucket["total"] += 1
                if outcome in ("pass", "fail", "uncertain"):
                    bucket[outcome] += 1
        return {k: dict(v) for k, v in counts.items()}


__all__ = ["VerificationRepository"]
