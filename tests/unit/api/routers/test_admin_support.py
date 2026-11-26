"""Unit tests for admin_support router: staff role + MFA enforcement."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin_support import AdminSupportState, router


def _make_client(role: str, state: AdminSupportState | None = None) -> TestClient:
    app = FastAPI()
    register_exception_handlers(app)
    app.state.admin_support_state = state or AdminSupportState()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="staff-1", email="staff@ex.com", name="Staff", role=role
    )
    return TestClient(app)


def test_admin_support_requires_staff_and_mfa() -> None:
    """Missing MFA or non-staff role returns 403; staff with MFA succeeds."""
    user_client = _make_client("user")
    assert (
        user_client.get(
            "/v1/admin/support/cases", headers={"X-MFA-Verified": "true"}
        ).status_code
        == 403
    )

    staff_client = _make_client("support")
    no_mfa = staff_client.get("/v1/admin/support/cases")
    assert no_mfa.status_code == 403

    create_no_mfa = staff_client.post(
        "/v1/admin/support/cases",
        json={"org_id": "org-1", "user_id": "u-1", "subject": "Help"},
    )
    assert create_no_mfa.status_code == 403

    created = staff_client.post(
        "/v1/admin/support/cases",
        headers={"X-MFA-Verified": "true"},
        json={"org_id": "org-1", "user_id": "u-1", "subject": "Task stuck"},
    )
    assert created.status_code == 200
    case_id = created.json()["id"]

    imp = staff_client.post(
        f"/v1/admin/support/cases/{case_id}/impersonate",
        headers={"X-MFA-Verified": "true"},
        json={"reason": "CASE-100 inspecting stuck task", "ttl_minutes": 15},
    )
    assert imp.status_code == 200
    assert imp.json()["case_id"] == case_id
