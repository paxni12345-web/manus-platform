"""Security tests verifying cross-tenant IDOR rejection across all API endpoints."""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.deps import AuthenticatedUser, get_app_settings, get_current_user
from apps.api.middleware.auth import AuthPrincipal, require_auth
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin import router as admin_router
from apps.api.routers.admin_sandboxes import router as admin_sandboxes_router
from apps.api.routers.admin_tasks import router as admin_tasks_router
from apps.api.routers.api_keys import router as api_keys_router
from apps.api.routers.files import router as files_router
from apps.api.routers.share import router as share_router
from apps.api.routers.uploads import router as uploads_router
from apps.api.services.sandbox_gateway import SandboxGateway
from packages.config.settings import Settings
from packages.contracts.errors import AppError, ErrorCode
from packages.db.base import Base
from packages.db.unit_of_work import UnitOfWork
from tests.fixtures.factories import (
    make_file_model,
    make_sandbox_model,
    make_task_model,
    make_user_model,
    persist_model,
)


@pytest.mark.asyncio
async def test_cross_tenant_idor_blocked_across_files_uploads_share_keys_and_admin(
    deterministic_env: Any,
) -> None:
    _ = deterministic_env
    cfg = Settings()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    alice_id = "01ARZ3NDEKTSV4RRFFQ69G5FAA"
    bob_id = "01ARZ3NDEKTSV4RRFFQ69G5FBB"
    task_a_id = "01ARZ3NDEKTSV4RRFFQ69G5FTA"
    file_a_id = "01ARZ3NDEKTSV4RRFFQ69G5FFA"
    sbx_a_id = "01ARZ3NDEKTSV4RRFFQ69G5FSA"

    async with UnitOfWork(session_factory=session_factory) as uow:
        await persist_model(
            uow.session,
            make_user_model(id=alice_id, email="alice@example.com", role="user"),
        )
        await persist_model(
            uow.session,
            make_user_model(id=bob_id, email="bob@example.com", role="user"),
        )
        await persist_model(
            uow.session,
            make_sandbox_model(id=sbx_a_id, task_id=task_a_id, status="busy"),
        )
        await persist_model(
            uow.session,
            make_task_model(
                id=task_a_id,
                user_id=alice_id,
                title="Alice Confidential Task",
                sandbox_id=sbx_a_id,
            ),
        )
        await persist_model(
            uow.session,
            make_file_model(
                id=file_a_id,
                task_id=task_a_id,
                path="secret.txt",
                storage_key="tasks/a/secret.txt",
                is_deliverable=True,
            ),
        )

    alice = AuthenticatedUser(
        id=alice_id, email="alice@example.com", name="Alice", role="user"
    )
    bob = AuthenticatedUser(id=bob_id, email="bob@example.com", name="Bob", role="user")
    actor = [alice]

    app = FastAPI()
    register_exception_handlers(app)
    app.state.session_factory = session_factory
    app.state.object_store = {"tasks/a/secret.txt": b"alice-only-data"}
    app.include_router(files_router)
    app.include_router(uploads_router)
    app.include_router(share_router)
    app.include_router(api_keys_router)
    app.include_router(admin_router)
    app.include_router(admin_tasks_router)
    app.include_router(admin_sandboxes_router)
    app.dependency_overrides[get_current_user] = lambda: actor[0]
    app.dependency_overrides[require_auth] = lambda: AuthPrincipal(
        user_id=actor[0].id, email=actor[0].email, role=actor[0].role
    )
    app.dependency_overrides[get_app_settings] = lambda: cfg

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        # Alice creates an upload, a share link, and an API key.
        up_init = await client.post(
            "/v1/uploads",
            json={"filename": "notes.txt", "mime": "text/plain", "size": 5},
        )
        upload_a_id = up_init.json()["file_id"]
        await client.put(f"/v1/uploads/{upload_a_id}/bytes", content=b"hello")

        share_res = await client.post(f"/v1/tasks/{task_a_id}/share")
        assert share_res.status_code == 200

        key_res = await client.post(
            "/v1/api-keys", json={"name": "alice-cli", "scopes": ["tasks:read"]}
        )
        key_a_id = key_res.json()["api_key"]["id"]

        # Switch authenticated principal to User B (Bob).
        actor[0] = bob

        # 1. Files endpoints: Bob cannot list, sign, download, or ZIP Alice's files.
        assert (await client.get(f"/v1/tasks/{task_a_id}/files")).status_code == 404
        assert (await client.get(f"/v1/files/{file_a_id}")).status_code == 404
        assert (
            await client.get(f"/v1/files/{file_a_id}", params={"download": "true"})
        ).status_code == 404
        assert (
            await client.post(f"/v1/tasks/{task_a_id}/files/zip")
        ).status_code == 404

        # 2. Uploads endpoints: Bob cannot overwrite or complete Alice's upload (404).
        assert (
            await client.put(f"/v1/uploads/{upload_a_id}/bytes", content=b"tamper")
        ).status_code == 404
        assert (
            await client.post(f"/v1/uploads/{upload_a_id}/complete")
        ).status_code == 404
        assert (
            await client.post(
                f"/v1/uploads/{upload_a_id}/complete",
                params={"task_id": task_a_id},
            )
        ).status_code == 404

        # 3. Share endpoints: Bob cannot create or revoke Alice's share link (404).
        assert (await client.post(f"/v1/tasks/{task_a_id}/share")).status_code == 404
        assert (await client.delete(f"/v1/tasks/{task_a_id}/share")).status_code == 404

        # 4. API Keys: Bob cannot revoke Alice's API key (404).
        assert (await client.delete(f"/v1/api-keys/{key_a_id}")).status_code == 404

        # 5. Admin endpoints: Bob is rejected with 403 AUTH_FORBIDDEN.
        assert (await client.get("/v1/admin/tasks")).status_code == 403
        assert (await client.get("/v1/admin/sandboxes")).status_code == 403
        assert (
            await client.post(f"/v1/admin/tasks/{task_a_id}/kill")
        ).status_code == 403

    # 6. SandboxGateway: Bob cannot access Alice's sandbox files, ports, or frames.
    gw = SandboxGateway(cfg, sandbox_files={(sbx_a_id, "secret.txt"): b"top-secret"})
    async with UnitOfWork(session_factory=session_factory) as uow:
        for coro in (
            gw.read_sandbox_file(
                uow, task_id=task_a_id, user_id=bob_id, path="secret.txt"
            ),
            gw.create_port_preview_url(
                uow, task_id=task_a_id, user_id=bob_id, port=8080
            ),
            gw.get_latest_browser_frame(uow, task_id=task_a_id, user_id=bob_id),
        ):
            with pytest.raises(AppError) as exc_info:
                await coro
            assert exc_info.value.code == ErrorCode.NOT_FOUND_TASK

    await engine.dispose()
