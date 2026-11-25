"""Unit tests for DlpGuardMiddleware: block executes before DB persistence."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.middleware.dlp_guard import DlpGuardMiddleware
from packages.contracts.enterprise import DlpAction, DlpPolicy, DlpRule, DlpScanPoint


def test_dlp_guard_blocks_before_db_persist() -> None:
    """DLP block rule aborts request with 403 before handler/DB persist runs."""
    persisted: list[str] = []
    policy = DlpPolicy(
        org_id="org-1",
        rules=[
            DlpRule(
                rule_id="block-api-key",
                category="api_key",
                scan_point=DlpScanPoint.user_prompt,
                action=DlpAction.block,
            )
        ],
    )
    app = FastAPI()
    app.add_middleware(
        DlpGuardMiddleware,
        policy_lookup=lambda oid: policy if oid == "org-1" else None,
    )

    @app.post("/v1/messages")
    def create_message(payload: dict[str, str]) -> dict[str, bool]:
        persisted.append(payload["text"])
        return {"saved": True}

    client = TestClient(app)
    blocked = client.post(
        "/v1/messages",
        headers={"X-Org-Id": "org-1"},
        json={"text": "here is sk-secretkey1234567890abcdef"},
    )
    assert blocked.status_code == 403
    assert persisted == []

    allowed = client.post(
        "/v1/messages",
        headers={"X-Org-Id": "org-1"},
        json={"text": "hello world"},
    )
    assert allowed.status_code == 200
    assert persisted == ["hello world"]
