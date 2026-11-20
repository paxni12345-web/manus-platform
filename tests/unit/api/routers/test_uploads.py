"""Unit tests for uploads router: presigned upload and malicious scan rejection."""

from __future__ import annotations

import hashlib
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import (
    AuthenticatedUser,
    get_app_settings,
    get_current_user,
    get_uow,
)
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.uploads import router
from packages.config.settings import Settings


@pytest.mark.asyncio
async def test_uploads_router_accepts_clean_file_and_rejects_failed_scan(
    deterministic_env: Any,
) -> None:
    _ = deterministic_env
    cfg = Settings()
    alice = AuthenticatedUser(
        id="usr_alice", email="alice@example.com", name="Alice", plan_id="pro"
    )

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: alice
    app.dependency_overrides[get_uow] = lambda: None
    app.dependency_overrides[get_app_settings] = lambda: cfg

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        # 1. Clean markdown upload succeeds.
        clean_bytes = b"# Project Spec\nAll checks green.\n"
        clean_sha = hashlib.sha256(clean_bytes).hexdigest()
        init_res = await client.post(
            "/v1/uploads",
            json={
                "filename": "spec.md",
                "mime": "text/markdown",
                "size": len(clean_bytes),
                "sha256": clean_sha,
            },
        )
        assert init_res.status_code == 201
        fid = init_res.json()["file_id"]

        put_res = await client.put(f"/v1/uploads/{fid}/bytes", content=clean_bytes)
        assert put_res.status_code == 200

        comp_res = await client.post(
            f"/v1/uploads/{fid}/complete", json={"sha256": clean_sha}
        )
        assert comp_res.status_code == 200
        assert comp_res.json()["path"] == "uploads/spec.md"

        # 2. Windows PE executable disguised as .png is rejected by security scan (422).
        bad_init = await client.post(
            "/v1/uploads",
            json={"filename": "avatar.png", "mime": "image/png", "size": 64},
        )
        assert bad_init.status_code == 201
        bad_fid = bad_init.json()["file_id"]
        await client.put(
            f"/v1/uploads/{bad_fid}/bytes",
            content=b"MZ\x90\x00\x03\x00\x00\x00pe-executable-header",
        )
        bad_comp = await client.post(f"/v1/uploads/{bad_fid}/complete")
        assert bad_comp.status_code == 422
        assert bad_comp.json()["code"] == "VALIDATION_ERROR"
