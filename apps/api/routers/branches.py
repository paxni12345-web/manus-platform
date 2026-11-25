"""FastAPI router for sandbox branch forking, selection, and time-travel restore.

Callers: apps.api.app_factory, Web branches UI, API unit tests.
Constraints: Never imports agent_core, tools, llm, context, or sandbox.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.common import Money, new_ulid
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.sandbox_ext2 import BranchSpec, BranchState

router = APIRouter(prefix="/v1/tasks", tags=["branches"])

_DEFAULT_TASK_BUDGET_CEILING = Decimal("5.000000")
_ACTIVE_BUDGET_STATES = frozenset(
    {
        BranchState.pending,
        BranchState.running,
        BranchState.completed,
        BranchState.selected,
    }
)


class ForkBranchesIn(BaseModel):
    """Request payload to fork one or more execution branches from a snapshot."""

    snapshot_id: str = Field(min_length=2, max_length=64)
    parent_id: str | None = Field(default=None, max_length=64)
    count: int = Field(default=1, ge=1, le=8)
    budget_usd: Money = Field(default=Decimal("0.500000"), ge=Decimal("0"))
    max_steps: int = Field(default=25, ge=1, le=500)
    labels: list[str] = Field(default_factory=list, max_length=8)


class RestoreSnapshotIn(BaseModel):
    """Request payload to restore a task sandbox to a prior snapshot."""

    snapshot_id: str = Field(min_length=2, max_length=64)
    step_seq: int | None = Field(default=None, ge=0)


def _get_task_store(request: Request) -> dict[str, dict[str, Any]]:
    store = _state_attr(request, "branch_tasks_store")
    if isinstance(store, dict):
        return store
    created: dict[str, dict[str, Any]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.branch_tasks_store = created
    return created


def _get_branch_store(request: Request) -> dict[str, list[BranchSpec]]:
    store = _state_attr(request, "branches_store")
    if isinstance(store, dict):
        return store
    created: dict[str, list[BranchSpec]] = {}
    if getattr(request, "app", None) is not None:
        request.app.state.branches_store = created
    return created


def _require_owned_task(
    task_id: str,
    user: AuthenticatedUser,
    task_store: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    task = task_store.get(task_id)
    if task is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Task {task_id!r} not found.")
    if str(task.get("owner_id", "")) != user.id:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "You do not have permission to access this task's branches.",
        )
    return task


@router.post("/{task_id}/fork")
def fork_branches(
    task_id: str,
    body: ForkBranchesIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    task_store: Annotated[dict[str, dict[str, Any]], Depends(_get_task_store)],
    branch_store: Annotated[dict[str, list[BranchSpec]], Depends(_get_branch_store)],
) -> dict[str, Any]:
    """Fork N branches from a snapshot after enforcing ownership and budget ceiling."""
    task = _require_owned_task(task_id, user, task_store)
    ceiling = Decimal(str(task.get("budget_ceiling_usd", _DEFAULT_TASK_BUDGET_CEILING)))

    existing = branch_store.get(task_id, [])
    allocated = sum(
        (b.budget_usd for b in existing if b.state in _ACTIVE_BUDGET_STATES),
        Decimal("0"),
    )
    requested_total = body.budget_usd * body.count
    if allocated + requested_total > ceiling:
        raise AppError(
            ErrorCode.QUOTA_EXCEEDED,
            "Requested branch budget exceeds remaining task budget ceiling.",
        )

    created: list[BranchSpec] = []
    for idx in range(body.count):
        default_label = f"branch-{len(existing) + idx + 1}"
        label = body.labels[idx] if idx < len(body.labels) else default_label
        spec = BranchSpec(
            branch_id=new_ulid(),
            task_id=task_id,
            parent_id=body.parent_id,
            snapshot_id=body.snapshot_id,
            state=BranchState.pending,
            budget_usd=body.budget_usd,
            max_steps=body.max_steps,
            label=label,
        )
        created.append(spec)

    branch_store.setdefault(task_id, []).extend(created)
    return {"branches": [b.model_dump(mode="json") for b in created]}


@router.get("/{task_id}/branches")
def list_branches(
    task_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    task_store: Annotated[dict[str, dict[str, Any]], Depends(_get_task_store)],
    branch_store: Annotated[dict[str, list[BranchSpec]], Depends(_get_branch_store)],
) -> dict[str, Any]:
    """List all branches for an owned task."""
    _require_owned_task(task_id, user, task_store)
    branches = branch_store.get(task_id, [])
    return {"branches": [b.model_dump(mode="json") for b in branches]}


@router.post("/{task_id}/branches/{branch_id}/select")
def select_branch(
    task_id: str,
    branch_id: str,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    task_store: Annotated[dict[str, dict[str, Any]], Depends(_get_task_store)],
    branch_store: Annotated[dict[str, list[BranchSpec]], Depends(_get_branch_store)],
) -> dict[str, Any]:
    """Select one winning branch and mark sibling branches as discarded."""
    _require_owned_task(task_id, user, task_store)
    branches = branch_store.get(task_id, [])
    target = next((b for b in branches if b.branch_id == branch_id), None)
    if target is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"Branch {branch_id!r} not found.")

    updated: list[BranchSpec] = []
    selected: BranchSpec | None = None
    for branch in branches:
        if branch.branch_id == branch_id:
            selected = branch.model_copy(update={"state": BranchState.selected})
            updated.append(selected)
        elif branch.state != BranchState.discarded:
            updated.append(branch.model_copy(update={"state": BranchState.discarded}))
        else:
            updated.append(branch)
    branch_store[task_id] = updated
    if selected is None:
        raise AppError(ErrorCode.INTERNAL_ERROR, "Selected branch missing.")
    return {"selected": selected.model_dump(mode="json")}


@router.post("/{task_id}/restore")
def restore_snapshot(
    task_id: str,
    body: RestoreSnapshotIn,
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
    task_store: Annotated[dict[str, dict[str, Any]], Depends(_get_task_store)],
) -> dict[str, Any]:
    """Record a time-travel restore request to a specific snapshot for an owned task."""
    task = _require_owned_task(task_id, user, task_store)
    task["active_snapshot_id"] = body.snapshot_id
    return {
        "task_id": task_id,
        "snapshot_id": body.snapshot_id,
        "step_seq": body.step_seq,
        "status": "restored",
    }


__all__ = ["ForkBranchesIn", "RestoreSnapshotIn", "router"]
