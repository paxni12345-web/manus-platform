"""FastAPI router for MLOps datasets, training runs, experiments, rollouts, prompts.

Callers: apps.api, admin MLOps UI, and test_admin_mlops.
Constraints: Enforces researcher/admin RBAC and owner-scoped IDOR checks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from apps.api.deps import AuthenticatedUser, _state_attr, get_current_user
from packages.contracts.errors import AppError, ErrorCode
from packages.contracts.mlops import (
    DatasetSpec,
    ExperimentRun,
    PromptVersion,
    RolloutConfig,
    RolloutStage,
    TrainingJobSpec,
)

router = APIRouter(tags=["admin-mlops"])
_MLOPS_ROLES = frozenset({"admin", "researcher", "ml_engineer"})


@dataclass
class AdminMLOpsState:
    """In-memory / app.state store for MLOps admin endpoints."""

    datasets: dict[str, DatasetSpec] = field(default_factory=dict)
    runs: dict[str, dict[str, Any]] = field(default_factory=dict)
    experiments: dict[str, ExperimentRun] = field(default_factory=dict)
    rollouts: dict[str, dict[str, Any]] = field(default_factory=dict)
    prompts: dict[str, PromptVersion] = field(default_factory=dict)


class RolloutPromoteIn(BaseModel):
    """Payload to advance a rollout stage with two-step confirmation."""

    target_stage: RolloutStage
    confirmed: bool = False
    second_approver_id: str | None = Field(default=None, min_length=1, max_length=128)


def _get_state(request: Request) -> AdminMLOpsState:
    state = _state_attr(request, "admin_mlops_state")
    if isinstance(state, AdminMLOpsState):
        return state
    created = AdminMLOpsState()
    if getattr(request, "app", None) is not None:
        request.app.state.admin_mlops_state = created
    return created


def require_mlops_role(
    user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    """Enforce researcher, ml_engineer, or admin role (403 otherwise)."""
    if user.role not in _MLOPS_ROLES:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Researcher or admin role required for MLOps endpoints.",
        )
    return user


def _check_owner_or_admin(user: AuthenticatedUser, owner_id: str) -> None:
    if user.role != "admin" and owner_id != user.id:
        raise AppError(
            ErrorCode.AUTH_FORBIDDEN,
            "Cannot access or mutate another researcher's MLOps resource.",
        )


@router.get("/v1/admin/mlops/datasets")
def list_datasets(
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """List datasets visible to the researcher (or all for admin)."""
    items = [
        d.model_dump(mode="json")
        for d in state.datasets.values()
        if user.role == "admin" or d.created_by == user.id
    ]
    return {"count": len(items), "items": items}


@router.post("/v1/admin/mlops/datasets")
def create_dataset(
    body: DatasetSpec,
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """Register a dataset version owned by the caller."""
    _check_owner_or_admin(user, body.created_by)
    state.datasets[body.id] = body
    return body.model_dump(mode="json")


def _require_item(store: dict[str, Any], item_id: str, label: str) -> Any:
    item = store.get(item_id)
    if item is None:
        raise AppError(ErrorCode.NOT_FOUND_TASK, f"{label} not found.")
    return item


@router.delete("/v1/admin/mlops/datasets/{dataset_id}")
def delete_dataset(
    dataset_id: str,
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """Delete a dataset owned by the caller (or any dataset for admin)."""
    ds = _require_item(state.datasets, dataset_id, "Dataset")
    _check_owner_or_admin(user, ds.created_by)
    del state.datasets[dataset_id]
    return {"deleted": True, "id": dataset_id}


@router.get("/v1/admin/mlops/runs")
def list_training_runs(
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """List training runs visible to the caller."""
    items = [
        r
        for r in state.runs.values()
        if user.role == "admin" or r["owner_id"] == user.id
    ]
    return {"count": len(items), "items": items}


@router.post("/v1/admin/mlops/runs")
def submit_training_run(
    body: TrainingJobSpec,
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """Submit a training job with budget cap."""
    entry = {
        "id": body.id,
        "owner_id": user.id,
        "spec": body.model_dump(mode="json"),
        "state": "queued",
    }
    state.runs[body.id] = entry
    return entry


@router.post("/v1/admin/mlops/runs/{run_id}/cancel")
def cancel_training_run(
    run_id: str,
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """Cancel a training run if owned by caller or admin."""
    entry: dict[str, Any] = _require_item(state.runs, run_id, "Training run")
    _check_owner_or_admin(user, str(entry["owner_id"]))
    entry["state"] = "cancelled"
    return entry


@router.get("/v1/admin/mlops/experiments")
def list_experiments(
    _user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """List recorded experiment runs."""
    items = [e.model_dump(mode="json") for e in state.experiments.values()]
    return {"count": len(items), "items": items}


@router.post("/v1/admin/mlops/experiments")
def create_experiment(
    body: ExperimentRun,
    _user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """Record a reproducible experiment run."""
    state.experiments[body.id] = body
    return body.model_dump(mode="json")


@router.get("/v1/admin/mlops/rollouts")
def list_rollouts(
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """List rollouts visible to the caller."""
    items = [
        r
        for r in state.rollouts.values()
        if user.role == "admin" or r["owner_id"] == user.id
    ]
    return {"count": len(items), "items": items}


@router.post("/v1/admin/mlops/rollouts")
def create_rollout(
    body: RolloutConfig,
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """Create a progressive rollout record."""
    entry = {
        "id": body.id,
        "owner_id": user.id,
        "config": body.model_dump(mode="json"),
        "stage": body.stage.value,
        "state": body.state,
    }
    state.rollouts[body.id] = entry
    return entry


@router.post("/v1/admin/mlops/rollouts/{rollout_id}/promote")
def promote_rollout(
    rollout_id: str,
    body: RolloutPromoteIn,
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """Promote rollout stage after explicit confirmation."""
    entry: dict[str, Any] = _require_item(state.rollouts, rollout_id, "Rollout")
    _check_owner_or_admin(user, str(entry["owner_id"]))
    if not body.confirmed:
        raise AppError(ErrorCode.VALIDATION_ERROR, "Confirmation required.")
    if body.target_stage == RolloutStage.production and not body.second_approver_id:
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Production promotion requires second approver."
        )
    entry["stage"] = body.target_stage.value
    return entry


@router.post("/v1/admin/mlops/rollouts/{rollout_id}/rollback")
def rollback_rollout(
    rollout_id: str,
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """Immediately roll back a rollout."""
    entry: dict[str, Any] = _require_item(state.rollouts, rollout_id, "Rollout")
    _check_owner_or_admin(user, str(entry["owner_id"]))
    entry["stage"] = RolloutStage.rolled_back.value
    entry["state"] = "rolled_back"
    return entry


@router.get("/v1/admin/mlops/prompts")
def list_prompts(
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """List prompt versions visible to the caller."""
    items = [
        p.model_dump(mode="json")
        for p in state.prompts.values()
        if user.role == "admin" or p.owner == user.id
    ]
    return {"count": len(items), "items": items}


@router.post("/v1/admin/mlops/prompts")
def create_prompt(
    body: PromptVersion,
    user: Annotated[AuthenticatedUser, Depends(require_mlops_role)],
    state: Annotated[AdminMLOpsState, Depends(_get_state)],
) -> dict[str, Any]:
    """Register a versioned prompt owned by the caller."""
    _check_owner_or_admin(user, body.owner)
    state.prompts[body.id] = body
    return body.model_dump(mode="json")
