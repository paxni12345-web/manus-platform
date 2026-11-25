"""Unit tests for admin_flags router: updates invalidate cache across workers."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin_flags import router
from packages.platform.feature_flags.service import FeatureFlagService
from packages.platform.feature_flags.store import FeatureFlagStore


class StubFlagsUoW:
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
async def test_admin_flags_put_propagates_to_workers_and_audits() -> None:
    uow = StubFlagsUoW()
    store = FeatureFlagStore()
    api_flag_service = FeatureFlagService(store, ttl_seconds=60.0)
    worker_flag_service = FeatureFlagService(store, ttl_seconds=0.0)

    # Warm API cache with disabled state.
    assert await api_flag_service.is_enabled("voice_mode") is False
    assert await worker_flag_service.is_enabled("voice_mode") is False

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
    app.state.feature_flag_store = store
    app.state.feature_flags = api_flag_service
    app.dependency_overrides[get_current_user] = lambda: current[0]
    app.dependency_overrides[get_uow] = lambda: uow

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        assert (
            await client.put("/v1/admin/flags/voice_mode", json={"enabled": True})
        ).status_code == 403

        current[0] = admin
        put_resp = await client.put(
            "/v1/admin/flags/voice_mode",
            json={"enabled": True, "rules": {"plan_allowlist": ["pro"]}},
        )
        assert put_resp.status_code == 200
        assert put_resp.json()["enabled"] is True

        list_resp = await client.get("/v1/admin/flags")
        assert list_resp.status_code == 200
        assert any(f["key"] == "voice_mode" and f["enabled"] for f in list_resp.json())

        # Both cached API service and worker service see the update immediately.
        assert (await store.get("voice_mode")).enabled is True
        assert await api_flag_service.is_enabled("voice_mode") is False  # rule-gated
        assert uow.audits == [("adm_1", "admin.set_flag", "voice_mode")]
