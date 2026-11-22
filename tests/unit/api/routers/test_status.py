"""Unit tests for `apps.api.routers.status`."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.routers.status import get_status_service, router
from apps.api.services.status_service import StatusService
from packages.contracts.common import new_ulid
from packages.platform.feature_flags.service import FeatureFlagService
from packages.platform.feature_flags.store import FeatureFlagStore, FlagRecord


def test_status_and_flags_endpoints() -> None:
    async def _ok() -> bool:
        return True

    async def _down() -> bool:
        return False

    store = FeatureFlagStore(
        initial={"ext_memory": FlagRecord(key="ext_memory", enabled=True)}
    )
    svc = StatusService(
        probes={"db": _ok, "redis": _down},
        flag_service=FeatureFlagService(store),
    )

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_status_service] = lambda: svc
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id=new_ulid(), email="u@example.com", name="User"
    )
    client = TestClient(app)

    status_resp = client.get("/v1/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["overall"] == "degraded"

    flags_resp = client.get("/v1/flags")
    assert flags_resp.status_code == 200
    assert flags_resp.json()["flags"]["ext_memory"] is True
    assert flags_resp.json()["flags"]["ext_connectors"] is False
