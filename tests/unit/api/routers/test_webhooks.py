"""Unit tests for POST /v1/webhooks/billing verifying HMAC auth and idempotency."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import get_app_settings, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.webhooks import router
from apps.api.services.billing_service import compute_webhook_signature
from packages.config.settings import Settings

WEBHOOK_SECRET = "whsec-unit-test-billing-hmac-secret-32b"


@dataclass
class FakeUser:
    id: str
    email: str = "alice@example.com"
    plan_id: str = "free"


class StubWebhookUoW:
    def __init__(self, user: FakeUser) -> None:
        self.user = user
        self.users = self
        self.audit = self
        self.audit_calls: list[dict[str, Any]] = []

    async def get(self, user_id: str) -> FakeUser | None:
        return self.user if user_id == self.user.id else None

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: dict[str, Any],
        ip: str | None,
    ) -> None:
        _ = (actor, action, target, ip)
        self.audit_calls.append(dict(meta))


@pytest.mark.asyncio
async def test_billing_webhook_rejects_bad_signature_401_and_applies_valid_plan(
    deterministic_env: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ = deterministic_env
    monkeypatch.setenv("BILLING_WEBHOOK_SECRET", WEBHOOK_SECRET)
    cfg = Settings()
    uow = StubWebhookUoW(FakeUser(id="usr_alice", plan_id="free"))

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_uow] = lambda: uow
    app.dependency_overrides[get_app_settings] = lambda: cfg

    payload_bytes = json.dumps(
        {
            "event_id": "evt_billing_001",
            "user_id": "usr_alice",
            "plan_id": "pro",
            "status": "active",
        }
    ).encode("utf-8")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        # Missing signature -> 401 AUTH_UNAUTHORIZED.
        missing = await client.post("/v1/webhooks/billing", content=payload_bytes)
        assert missing.status_code == 401
        assert missing.json()["code"] == "AUTH_UNAUTHORIZED"
        assert uow.user.plan_id == "free"

        # Tampered signature -> 401 AUTH_UNAUTHORIZED.
        bad_sig = await client.post(
            "/v1/webhooks/billing",
            content=payload_bytes,
            headers={"X-Billing-Signature": "sha256=deadbeef"},
        )
        assert bad_sig.status_code == 401
        assert uow.user.plan_id == "free"

        # Valid HMAC signature -> 200 and upgrades plan to pro.
        valid_sig = compute_webhook_signature(payload_bytes, WEBHOOK_SECRET)
        ok_resp = await client.post(
            "/v1/webhooks/billing",
            content=payload_bytes,
            headers={"X-Billing-Signature": valid_sig},
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json() == {"ok": True}
        assert uow.user.plan_id == "pro"
        assert len(uow.audit_calls) == 1

        # Duplicate replay of the same event_id is idempotent (no duplicate audit).
        dup_resp = await client.post(
            "/v1/webhooks/billing",
            content=payload_bytes,
            headers={"X-Billing-Signature": valid_sig},
        )
        assert dup_resp.status_code == 200
        assert len(uow.audit_calls) == 1
