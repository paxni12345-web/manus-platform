"""Unit tests for apps/api/routers/branches.py (IDOR + pre-fork budget ceiling)."""

from __future__ import annotations

from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.branches import router


def _build_app() -> tuple[FastAPI, dict[str, AuthenticatedUser]]:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    current_user = {
        "user": AuthenticatedUser(id="user_a", email="a@test", name="A"),
    }
    app.dependency_overrides[get_current_user] = lambda: current_user["user"]
    app.state.branch_tasks_store = {
        "task_1": {
            "owner_id": "user_a",
            "budget_ceiling_usd": Decimal("1.000000"),
        }
    }
    return app, current_user


def test_branches_router_budget_ceiling_and_lifecycle() -> None:
    """Verify pre-fork budget ceiling blocks over-allocation before creating."""
    app, _ = _build_app()
    client = TestClient(app)

    # 3 * 0.50 = 1.50 > 1.00 ceiling -> 402 QUOTA_EXCEEDED, no branches created
    over = client.post(
        "/v1/tasks/task_1/fork",
        json={"snapshot_id": "snap_01", "count": 3, "budget_usd": "0.50"},
    )
    assert over.status_code == 402
    listed_after_over = client.get("/v1/tasks/task_1/branches")
    assert listed_after_over.status_code == 200
    assert listed_after_over.json()["branches"] == []

    # 2 * 0.50 = 1.00 <= 1.00 ceiling -> succeeds
    ok = client.post(
        "/v1/tasks/task_1/fork",
        json={
            "snapshot_id": "snap_01",
            "count": 2,
            "budget_usd": "0.50",
            "labels": ["alpha", "beta"],
        },
    )
    assert ok.status_code == 200
    branches = ok.json()["branches"]
    assert len(branches) == 2

    # Selecting first branch marks second as discarded
    first_id = branches[0]["branch_id"]
    sel = client.post(f"/v1/tasks/task_1/branches/{first_id}/select")
    assert sel.status_code == 200
    assert sel.json()["selected"]["state"] == "selected"

    listed = client.get("/v1/tasks/task_1/branches").json()["branches"]
    states = {b["branch_id"]: b["state"] for b in listed}
    assert states[branches[0]["branch_id"]] == "selected"
    assert states[branches[1]["branch_id"]] == "discarded"

    # Restore snapshot
    restored = client.post(
        "/v1/tasks/task_1/restore",
        json={"snapshot_id": "snap_01", "step_seq": 4},
    )
    assert restored.status_code == 200
    assert restored.json()["status"] == "restored"


def test_branches_router_idor_blocks_other_users() -> None:
    """Verify non-owners cannot fork, list, select, or restore another user's task."""
    app, current_user = _build_app()
    client = TestClient(app)

    ok = client.post(
        "/v1/tasks/task_1/fork",
        json={"snapshot_id": "snap_01", "count": 1, "budget_usd": "0.25"},
    )
    branch_id = ok.json()["branches"][0]["branch_id"]

    current_user["user"] = AuthenticatedUser(id="user_b", email="b@test", name="B")
    assert client.get("/v1/tasks/task_1/branches").status_code == 403
    assert (
        client.post(
            "/v1/tasks/task_1/fork",
            json={"snapshot_id": "snap_01", "count": 1, "budget_usd": "0.25"},
        ).status_code
        == 403
    )
    assert (
        client.post(f"/v1/tasks/task_1/branches/{branch_id}/select").status_code == 403
    )
    assert (
        client.post(
            "/v1/tasks/task_1/restore",
            json={"snapshot_id": "snap_01"},
        ).status_code
        == 403
    )
