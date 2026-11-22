"""FastAPI router for task acceptance criteria and blind verification results.

Callers: apps.api.routers, web verify UI, and unit tests.
Constraints: Enforces task owner IDOR checks; NEVER imports packages.agent_core.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user, get_uow
from packages.contracts.common import utc_now
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.verify import (
    AcceptanceCriteria,
    CriteriaEditor,
    CriteriaItem,
)
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.verification_repo import VerificationRepository

router = APIRouter(prefix="/v1/tasks/{task_id}", tags=["verification"])


class CriteriaUpdateIn(BaseModel):
    """Request payload for updating user-editable acceptance criteria."""

    items: list[CriteriaItem] = Field(default_factory=list)


def _get_state_dict(request: Request, attr: str) -> dict[str, Any]:
    existing = _state_attr(request, attr)
    if isinstance(existing, dict):
        return existing
    created: dict[str, Any] = {}
    if getattr(request, "app", None) is not None:
        setattr(request.app.state, attr, created)
    return created


async def _require_owned_task(uow: Any, task_id: str, user: AuthenticatedUser) -> None:
    task = await TaskRepository(uow.session).get_for_user(task_id, user.id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, "Task not found.")


@router.get("/criteria")
async def get_task_criteria(
    task_id: str,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Return current acceptance criteria for an owned task."""
    await _require_owned_task(uow, task_id, user)
    store = _get_state_dict(request, "verification_criteria_store")
    if task_id in store:
        return dict(store[task_id])

    runs = await VerificationRepository(uow.session).list_by_task(
        task_id,
        owner_user_id=user.id,
        limit=1,
    )
    if runs:
        return dict(runs[0].criteria)

    return AcceptanceCriteria(task_id=task_id, version=1, items=[]).model_dump(
        mode="json"
    )


@router.put("/criteria")
async def update_task_criteria(
    task_id: str,
    body: CriteriaUpdateIn,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """Save user-edited criteria (locked) and trigger re-verify if already checked."""
    await _require_owned_task(uow, task_id, user)
    criteria_store = _get_state_dict(request, "verification_criteria_store")
    reverify_store = _get_state_dict(request, "verification_reverify_store")

    prev_version = 0
    if task_id in criteria_store and isinstance(criteria_store[task_id], dict):
        prev_version = int(criteria_store[task_id].get("version", 0))

    runs = await VerificationRepository(uow.session).list_by_task(
        task_id,
        owner_user_id=user.id,
        limit=1,
    )
    if prev_version == 0 and runs:
        prev_version = int(runs[0].criteria.get("version", 1))

    locked_items = [
        item.model_copy(update={"edited_by": CriteriaEditor.user, "locked": True})
        for item in body.items
    ]
    updated = AcceptanceCriteria(
        task_id=task_id,
        version=prev_version + 1,
        items=locked_items,
        updated_by=CriteriaEditor.user,
        updated_at=utc_now(),
    ).model_dump(mode="json")
    criteria_store[task_id] = updated

    reverify_required = len(runs) > 0
    reverify_status = "pending" if reverify_required else "idle"
    reverify_store[task_id] = {
        "reverify_required": reverify_required,
        "reverify_status": reverify_status,
        "criteria_version": updated["version"],
    }

    return {
        "criteria": updated,
        "reverify_required": reverify_required,
        "reverify_status": reverify_status,
    }


@router.get("/verification")
async def get_task_verification(
    task_id: str,
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    uow: Annotated[Any, Depends(get_uow)],
) -> dict[str, Any]:
    """List verification runs and re-verify state for an owned task."""
    await _require_owned_task(uow, task_id, user)
    runs = await VerificationRepository(uow.session).list_by_task(
        task_id,
        owner_user_id=user.id,
    )
    reverify_store = _get_state_dict(request, "verification_reverify_store")
    reverify = reverify_store.get(
        task_id,
        {"reverify_required": False, "reverify_status": "idle"},
    )
    return {
        "task_id": task_id,
        "runs": [
            {
                "id": r.id,
                "task_id": r.task_id,
                "criteria": r.criteria,
                "verdict": r.verdict,
                "rounds": r.rounds,
                "total_cost_usd": str(r.total_cost_usd),
                "created_at": r.created_at.isoformat(),
            }
            for r in runs
        ],
        "reverify_required": bool(reverify.get("reverify_required", False)),
        "reverify_status": str(reverify.get("reverify_status", "idle")),
    }


__all__ = ["CriteriaUpdateIn", "router"]
