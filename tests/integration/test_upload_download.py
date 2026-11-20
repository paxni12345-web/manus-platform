"""Integration tests for presigned upload -> security scan -> workspace -> download."""

from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.deps import AuthenticatedUser, get_app_settings, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.files import router as files_router
from apps.api.routers.uploads import router as uploads_router
from packages.config.settings import Settings
from packages.db.base import Base
from packages.db.unit_of_work import UnitOfWork
from tests.fixtures.factories import (
    make_task_model,
    make_user_model,
    persist_model,
)


def _build_zip(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_upload_scan_workspace_stage_and_download_roundtrip(
    deterministic_env: Any, tmp_workspace: Path
) -> None:
    _ = deterministic_env
    cfg = Settings()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    user_id = "01ARZ3NDEKTSV4RRFFQ69G5FA2"
    task_id = "01ARZ3NDEKTSV4RRFFQ69G5FT2"
    async with UnitOfWork(session_factory=session_factory) as uow:
        await persist_model(
            uow.session,
            make_user_model(id=user_id, email="uploader@example.com", plan_id="pro"),
        )
        await persist_model(
            uow.session,
            make_task_model(id=task_id, user_id=user_id, title="Upload Task"),
        )

    shared_store: dict[str, bytes] = {}
    principal = AuthenticatedUser(
        id=user_id, email="uploader@example.com", name="Uploader", plan_id="pro"
    )

    app = FastAPI()
    register_exception_handlers(app)
    app.state.session_factory = session_factory
    app.state.object_store = shared_store
    app.state.workspace_dir = tmp_workspace
    app.include_router(uploads_router)
    app.include_router(files_router)
    app.dependency_overrides[get_current_user] = lambda: principal
    app.dependency_overrides[get_app_settings] = lambda: cfg

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        # 1. Valid CSV upload -> scan -> /workspace/uploads/input.csv -> download.
        csv_bytes = b"symbol,price\nPTT,34.25\nAOT,61.50\n"
        csv_sha = hashlib.sha256(csv_bytes).hexdigest()
        presign = await client.post(
            "/v1/uploads",
            json={
                "filename": "input.csv",
                "mime": "text/csv",
                "size": len(csv_bytes),
                "sha256": csv_sha,
            },
        )
        assert presign.status_code == 201
        fid = presign.json()["file_id"]

        put_resp = await client.put(f"/v1/uploads/{fid}/bytes", content=csv_bytes)
        assert put_resp.status_code == 200

        comp = await client.post(
            f"/v1/uploads/{fid}/complete",
            params={"task_id": task_id},
            json={"sha256": csv_sha},
        )
        assert comp.status_code == 200
        assert (tmp_workspace / "uploads" / "input.csv").read_bytes() == csv_bytes

        files_list = await client.get(f"/v1/tasks/{task_id}/files")
        assert files_list.status_code == 200
        assert [item["path"] for item in files_list.json()["items"]] == [
            "uploads/input.csv"
        ]

        signed = await client.get(f"/v1/files/{fid}")
        assert signed.status_code == 200
        dl = await client.get(signed.json()["url"])
        assert dl.status_code == 200
        assert dl.content == csv_bytes
        assert dl.headers["x-content-type-options"] == "nosniff"

        # 2. ZIP archive containing path traversal entry (../evil.sh) is rejected (422).
        traversal_zip = _build_zip({"../evil.sh": b"#!/bin/sh\nwhoami\n"})
        z_init = await client.post(
            "/v1/uploads",
            json={
                "filename": "bundle.zip",
                "mime": "application/zip",
                "size": len(traversal_zip),
            },
        )
        z_fid = z_init.json()["file_id"]
        await client.put(f"/v1/uploads/{z_fid}/bytes", content=traversal_zip)
        z_comp = await client.post(f"/v1/uploads/{z_fid}/complete")
        assert z_comp.status_code == 422

        # 3. ZIP bomb (high compression ratio > 100x) is rejected (422).
        bomb_zip = _build_zip({"zeros.txt": b"0" * (500 * 1024)})
        b_init = await client.post(
            "/v1/uploads",
            json={
                "filename": "bomb.zip",
                "mime": "application/zip",
                "size": len(bomb_zip),
            },
        )
        b_fid = b_init.json()["file_id"]
        await client.put(f"/v1/uploads/{b_fid}/bytes", content=bomb_zip)
        b_comp = await client.post(f"/v1/uploads/{b_fid}/complete")
        assert b_comp.status_code == 422

    await engine.dispose()
