"""Unit tests for admin_moderation router: queue inspection and audited decisions."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin_moderation import router


class StubModerationUoW:
    def __init__(self) -> None:
        self.audits: list[tuple[str, str, str]] = []
        self.audit = self

    async def record(
        self,
        actor: str,
        action: str,
        target: str,
        meta: dict[str, Any],
        ip: str | None,
    ) -> None:
        _ = (meta, ip)
        self.audits.append((actor, action, target))


@pytest.mark.asyncio
async def test_admin_moderation_queue_and_decision_records_audit() -> None:
    uow = StubModerationUoW()
    regular = AuthenticatedUser(
        id="usr_1", email="u@example.com", name="User", role="user"
    )
    admin = AuthenticatedUser(
        id="adm_1", email="a@example.com", name="Admin", role="admin"
    )
    current = [regular]

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.state.moderation_queue = {
        "mod_1": {
            "id": "mod_1",
            "target_type": "task",
            "target_id": "tsk_99",
            "reason": "policy_flag",
            "status": "pending",
        }
    }
    app.dependency_overrides[get_current_user] = lambda: current[0]
    app.dependency_overrides[get_uow] = lambda: uow

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        assert (await client.get("/v1/admin/moderation/queue")).status_code == 403

        current[0] = admin
        q_resp = await client.get("/v1/admin/moderation/queue?status=pending")
        assert q_resp.status_code == 200
        assert len(q_resp.json()) == 1

        dec_resp = await client.post(
            "/v1/admin/moderation/mod_1/decision",
            json={"decision": "rejected", "reason": "Confirmed abuse"},
        )
        assert dec_resp.status_code == 200
        assert dec_resp.json()["status"] == "rejected"
        assert dec_resp.json()["decided_by"] == "adm_1"
        assert uow.audits == [("adm_1", "admin.moderation_decision", "mod_1")]
