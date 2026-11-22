"""Unit tests for `apps.api.middleware.maintenance`."""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.middleware.maintenance import MaintenanceMiddleware
from packages.platform.maintenance_mode import MaintenanceMode


@pytest.mark.asyncio
async def test_maintenance_middleware_blocks_writes_and_allows_reads() -> None:
    mm = MaintenanceMode()
    await mm.set_enabled(True, message="Read-only window")

    app = FastAPI()

    @app.get("/items")
    async def _get() -> dict[str, str]:
        return {"ok": "read"}

    @app.post("/items")
    async def _post() -> dict[str, str]:
        return {"ok": "write"}

    wrapped = MaintenanceMiddleware(app, maintenance=mm)
    client = TestClient(wrapped)

    assert client.get("/items").status_code == 200
    resp = client.post("/items")
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "MAINTENANCE_MODE"
