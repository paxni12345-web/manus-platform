"""Unit tests for `apps.api.routers.policy_docs`."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.policy_docs import router
from packages.contracts.org import Role


def _build_app(current_user: list[AuthenticatedUser]) -> FastAPI:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.org_members_store = {
        "org-1": {
            "u-admin": {
                "user_id": "u-admin",
                "role": Role.admin.value,
                "status": "active",
            },
            "u-member": {
                "user_id": "u-member",
                "role": Role.member.value,
                "status": "active",
            },
        },
        "org-2": {
            "u-other-admin": {
                "user_id": "u-other-admin",
                "role": Role.owner.value,
                "status": "active",
            }
        },
    }
    app.dependency_overrides[get_current_user] = lambda: current_user[0]
    return app


def test_policy_docs_rbac_and_idor_guards() -> None:
    """Only org admins of target org may read, edit, lint, or simulate policies."""
    holder = [
        AuthenticatedUser(
            id="u-member", email="m@org1.local", name="Member", role="member"
        )
    ]
    app = _build_app(holder)
    client = TestClient(app)

    # Non-admin member in org-1 is denied
    assert client.get("/v1/orgs/org-1/security/policy").status_code == 403
    assert (
        client.put(
            "/v1/orgs/org-1/security/policy",
            json={"source": "deny tool shell_exec"},
        ).status_code
        == 403
    )

    # Admin of org-2 attempting IDOR against org-1 is denied
    holder[0] = AuthenticatedUser(
        id="u-other-admin", email="a@org2.local", name="OtherAdmin", role="owner"
    )
    assert client.get("/v1/orgs/org-1/security/policy").status_code == 403
    assert (
        client.post(
            "/v1/orgs/org-1/security/policies/simulate",
            json={"tool_name": "send_email", "taint_sources": ["untrusted_web"]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/v1/orgs/org-1/security/policies/lint",
            json={"source": "deny tool shell_exec"},
        ).status_code
        == 403
    )


def test_policy_docs_crud_lint_and_readonly_simulate() -> None:
    """Admin can publish, lint, rollback, and simulate without mutating stored state."""
    holder = [
        AuthenticatedUser(
            id="u-admin", email="a@org1.local", name="Admin", role="admin"
        )
    ]
    app = _build_app(holder)
    client = TestClient(app)

    # Lint valid & invalid
    bad_lint = client.post(
        "/v1/orgs/org-1/security/policies/lint",
        json={"source": "invalid syntax line"},
    )
    assert bad_lint.status_code == 200
    assert bad_lint.json()["valid"] is False
    assert len(bad_lint.json()["errors"]) == 1

    # Publish v1
    v1 = client.put(
        "/v1/orgs/org-1/security/policy",
        json={"source": "deny tool deploy_site\nask tool send_email when tainted"},
    )
    assert v1.status_code == 200
    assert v1.json()["version"] == 1
    assert v1.json()["status"] == "active"

    # Simulate read-only with override & active source; store stays at 1 version
    sim1 = client.post(
        "/v1/orgs/org-1/security/policies/simulate",
        json={
            "tool_name": "send_email",
            "taint_sources": ["untrusted_web"],
        },
    )
    assert sim1.status_code == 200
    assert sim1.json()["action"] == "ask"

    sim_override = client.post(
        "/v1/orgs/org-1/security/policies/simulate",
        json={
            "tool_name": "send_email",
            "taint_sources": ["untrusted_web"],
            "source": "deny tool send_email",
        },
    )
    assert sim_override.status_code == 200
    assert sim_override.json()["action"] == "deny"

    # Verify simulate caused zero DB/store mutation
    fetched = client.get("/v1/orgs/org-1/security/policy")
    assert fetched.status_code == 200
    assert len(fetched.json()["versions"]) == 1
    assert fetched.json()["active"]["version"] == 1

    # Publish v2 then rollback to v1
    v2 = client.put(
        "/v1/orgs/org-1/security/policy",
        json={"source": "allow tool deploy_site"},
    )
    assert v2.status_code == 200 and v2.json()["version"] == 2

    rb = client.put(
        "/v1/orgs/org-1/security/policy",
        json={"rollback_version": 1},
    )
    assert rb.status_code == 200
    assert rb.json()["version"] == 3
    assert "deny tool deploy_site" in rb.json()["source"]
