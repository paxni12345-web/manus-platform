"""Unit tests for DLP API router: admin-only access and redacted findings."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.dlp import DlpState, router
from packages.contracts.enterprise import DlpAction, DlpFinding, DlpScanPoint


def _make_client(role: str = "admin") -> tuple[TestClient, DlpState]:
    app = FastAPI()
    register_exception_handlers(app)
    state = DlpState()
    app.state.dlp_state = state
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="u-1", email="sec@ex.com", name="Sec", role=role
    )
    return TestClient(app), state


def test_dlp_requires_admin_role() -> None:
    """Non-admin users receive 403 on DLP policy endpoints."""
    client, _ = _make_client(role="user")
    res = client.get("/v1/orgs/org-1/dlp-policy")
    assert res.status_code == 403


def test_dlp_findings_never_contain_raw_sensitive_value() -> None:
    """Findings and test responses only return value_hash and [REDACTED]."""
    client, state = _make_client(role="admin")
    put_res = client.put(
        "/v1/orgs/org-1/dlp-policy",
        json={
            "default_action": "warn",
            "rules": [
                {
                    "rule_id": "r-key",
                    "category": "api_key",
                    "scan_point": "user_prompt",
                    "action": "block",
                    "severity": "critical",
                    "enabled": True,
                }
            ],
        },
    )
    assert put_res.status_code == 200
    assert put_res.json()["version"] == 1

    secret = "sk-supersecretkey1234567890"
    test_res = client.post(
        "/v1/orgs/org-1/dlp/test",
        json={"text": f"please use {secret}", "scan_point": "user_prompt"},
    )
    assert test_res.status_code == 200
    body = test_res.json()
    assert body["persisted"] is False
    assert body["matched_count"] == 1
    assert secret not in test_res.text
    assert state.findings.get("org-1") is None

    state.findings["org-1"] = [
        DlpFinding(
            rule_id="r-key",
            category="api_key",
            scan_point=DlpScanPoint.user_prompt,
            action=DlpAction.block,
            severity="critical",
            value_hash="a" * 64,
            redacted_preview="[REDACTED]",
            start_offset=0,
            end_offset=10,
        )
    ]
    findings_res = client.get("/v1/orgs/org-1/dlp-findings")
    assert findings_res.status_code == 200
    assert secret not in findings_res.text
    assert findings_res.json()["items"][0]["redacted_preview"] == "[REDACTED]"
