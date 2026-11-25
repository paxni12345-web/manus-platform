"""Unit tests for org_keys router: step-up enforcement and multi-approver revoke."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.org_keys import OrgKeysState, router


def test_org_keys_requires_step_up_and_multi_approver() -> None:
    """Missing step-up returns 403; revocation requires independent approvers."""
    app = FastAPI()
    register_exception_handlers(app)
    app.state.org_keys_state = OrgKeysState()
    app.include_router(router)
    current = {"id": "admin-1"}
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=current["id"], email="a@ex.com", name="Admin", role="admin"
    )
    client = TestClient(app)

    no_step_up = client.put(
        "/v1/orgs/org-1/keys",
        json={"provider": "aws_kms", "key_ref": "arn:aws:kms:us-east-1:1:key/k1"},
    )
    assert no_step_up.status_code == 403

    hdrs = {"X-Step-Up-Token": "stepup-ok"}
    ok = client.put(
        "/v1/orgs/org-1/keys",
        headers=hdrs,
        json={"provider": "aws_kms", "key_ref": "arn:aws:kms:us-east-1:1:key/k1"},
    )
    assert ok.status_code == 200

    init = client.post(
        "/v1/orgs/org-1/keys/revoke",
        headers=hdrs,
        json={"required_approvals": 2},
    )
    assert init.status_code == 200
    req_id = init.json()["approval_request"]["request_id"]

    self_app = client.post(
        f"/v1/orgs/org-1/keys/approvals/{req_id}/approve", headers=hdrs
    )
    assert self_app.status_code == 403

    for approver in ("admin-2", "admin-3"):
        current["id"] = approver
        res = client.post(
            f"/v1/orgs/org-1/keys/approvals/{req_id}/approve", headers=hdrs
        )
        assert res.status_code == 200

    final = client.post(
        "/v1/orgs/org-1/keys/revoke",
        headers=hdrs,
        json={"approval_request_id": req_id},
    )
    assert final.status_code == 200
    assert final.json()["status"] == "revoked"
