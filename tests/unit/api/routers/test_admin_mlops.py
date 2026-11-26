"""Unit tests for admin_mlops router: RBAC role checks and IDOR prevention."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin_mlops import AdminMLOpsState, router


def _client(
    user_id: str, role: str, state: AdminMLOpsState | None = None
) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.state.admin_mlops_state = state or AdminMLOpsState()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=user_id, email=f"{user_id}@ex.com", name=user_id, role=role
    )
    return TestClient(app)


def test_admin_mlops_rbac_blocks_non_researcher_roles() -> None:
    """Standard user and support roles receive 403 across all MLOps endpoints."""
    for role in ("user", "support"):
        c = _client("u-1", role)
        assert c.get("/v1/admin/mlops/datasets").status_code == 403
        assert c.get("/v1/admin/mlops/runs").status_code == 403
        assert c.get("/v1/admin/mlops/experiments").status_code == 403
        assert c.get("/v1/admin/mlops/rollouts").status_code == 403
        assert c.get("/v1/admin/mlops/prompts").status_code == 403


def test_admin_mlops_idor_and_lifecycle_across_endpoints() -> None:
    """Researchers cannot mutate another researcher's resources; admin can."""
    state = AdminMLOpsState()
    r1 = _client("res-1", "researcher", state)
    r2 = _client("res-2", "researcher", state)
    admin = _client("adm-1", "admin", state)

    ds_resp = r1.post(
        "/v1/admin/mlops/datasets",
        json={
            "id": "ds-1",
            "name": "sft",
            "version": "v1",
            "recipe": {},
            "card_key": "s3://cards/v1.md",
            "created_by": "res-1",
        },
    )
    assert ds_resp.status_code == 200
    assert r2.delete("/v1/admin/mlops/datasets/ds-1").status_code == 403
    assert r2.get("/v1/admin/mlops/datasets").json()["count"] == 0

    run_resp = r1.post(
        "/v1/admin/mlops/runs",
        json={
            "id": "run-1",
            "base_model": "qwen2.5",
            "dataset_version": "v1",
            "method": "sft",
            "budget_usd": "100.00",
        },
    )
    assert run_resp.status_code == 200
    assert r2.post("/v1/admin/mlops/runs/run-1/cancel").status_code == 403

    rollout_resp = r1.post(
        "/v1/admin/mlops/rollouts",
        json={
            "id": "ro-1",
            "subject_type": "model",
            "subject_ref": "qwen-v1",
        },
    )
    assert rollout_resp.status_code == 200
    assert (
        r2.post(
            "/v1/admin/mlops/rollouts/ro-1/promote",
            json={"target_stage": "canary", "confirmed": True},
        ).status_code
        == 403
    )
    assert (
        r1.post(
            "/v1/admin/mlops/rollouts/ro-1/promote",
            json={"target_stage": "production", "confirmed": True},
        ).status_code
        == 422
    )
    assert (
        admin.post(
            "/v1/admin/mlops/rollouts/ro-1/promote",
            json={
                "target_stage": "production",
                "confirmed": True,
                "second_approver_id": "adm-2",
            },
        ).status_code
        == 200
    )
    assert admin.delete("/v1/admin/mlops/datasets/ds-1").status_code == 200
