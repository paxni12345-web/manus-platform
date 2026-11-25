"""FastAPI router for multi-agent team trees and shared blackboard inspection.

Callers: apps.api.app_factory, Web team inspection UI, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.multi import AgentRunStatus
from packages.db.repositories.agent_run_repo import AgentRunRepository
from packages.db.repositories.task_repo import TaskRepository

router = APIRouter(prefix="/v1/tasks", tags=["team"])


class AgentRunOut(BaseModel):
    """Serialized node in a task's multi-agent execution tree."""

    id: str
    task_id: str
    parent_id: str | None
    role: str
    state: AgentRunStatus
    cost_usd: Decimal
    started_at: datetime | None
    ended_at: datetime | None


class TeamTreeOut(BaseModel):
    """Response payload for GET /v1/tasks/{task_id}/team."""

    task_id: str
    nodes: list[AgentRunOut]
    total_cost_usd: Decimal


class BlackboardEntryOut(BaseModel):
    """Serialized persisted blackboard entry for a task."""

    id: str
    task_id: str
    key: str
    version: int
    author_role: str
    value_ref: str
    updated_at: datetime


class TeamBlackboardOut(BaseModel):
    """Response payload for GET /v1/tasks/{task_id}/blackboard."""

    task_id: str
    entries: list[BlackboardEntryOut]


async def _require_owned_task(uow: Any, task_id: str, user_id: str) -> None:
    task = await TaskRepository(uow.session).get_for_user(task_id, user_id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Task not found.")


@router.get("/{task_id}/team", response_model=TeamTreeOut)
async def get_task_team(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> TeamTreeOut:
    """Return the multi-agent execution tree and total cost for an owned task."""
    await _require_owned_task(uow, task_id, user.id)
    runs = await AgentRunRepository(uow.session).list_tree_for_task(task_id)
    nodes = [
        AgentRunOut(
            id=run.id,
            task_id=run.task_id,
            parent_id=run.parent_id,
            role=run.role,
            state=AgentRunStatus(run.state),
            cost_usd=run.cost,
            started_at=run.started_at,
            ended_at=run.ended_at,
        )
        for run in runs
    ]
    total_cost = sum((node.cost_usd for node in nodes), Decimal("0"))
    return TeamTreeOut(task_id=task_id, nodes=nodes, total_cost_usd=total_cost)


@router.get("/{task_id}/blackboard", response_model=TeamBlackboardOut)
async def get_task_blackboard(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> TeamBlackboardOut:
    """Return persisted blackboard entries for an owned task."""
    await _require_owned_task(uow, task_id, user.id)
    rows = await AgentRunRepository(uow.session).list_blackboard_entries(task_id)
    entries = [
        BlackboardEntryOut(
            id=row.id,
            task_id=row.task_id,
            key=row.key,
            version=row.version,
            author_role=row.author_role,
            value_ref=row.value_ref,
            updated_at=row.updated_at,
        )
        for row in rows
    ]
    return TeamBlackboardOut(task_id=task_id, entries=entries)


__all__ = ["router"]
