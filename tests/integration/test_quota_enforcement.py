"""Integration tests for QuotaService, UsageService, BillingService, and API routes."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import httpx
import pytest
from fastapi import Depends, FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.deps import (
    AuthenticatedUser,
    get_app_settings,
    get_current_user,
    get_uow,
)
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.uploads import router as uploads_router
from apps.api.routers.usage import router as usage_router
from apps.api.services.billing_service import BillingService
from apps.api.services.quota_service import QuotaService
from packages.config.settings import Settings
from packages.contracts.api import BillingWebhookEvent, CreateTaskRequest
from packages.contracts.common import UserId
from packages.db.base import Base
from packages.db.unit_of_work import UnitOfWork
from tests.fixtures.factories import (
    make_task_model,
    make_usage_model,
    make_user_model,
    persist_model,
)


@pytest.mark.asyncio
async def test_quota_concurrency_monthly_budget_upload_and_billing_upgrade(
    deterministic_env: Any,
) -> None:
    _ = deterministic_env
    cfg = Settings()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    now = datetime(2026, 11, 15, 12, 0, tzinfo=UTC)
    async with UnitOfWork(session_factory=session_factory) as uow:
        user = make_user_model(
            id="01ARZ3NDEKTSV4RRFFQ69G5FA1",
            email="quota@example.com",
            plan_id="free",
        )
        await persist_model(uow.session, user)
        t1 = make_task_model(user_id=user.id, status="running")
        t2 = make_task_model(user_id=user.id, status="queued")
        await persist_model(uow.session, t1)
        await persist_model(uow.session, t2)
        await persist_model(
            uow.session,
            make_usage_model(
                user_id=user.id,
                task_id=t1.id,
                amount_usd=Decimal("4.60"),
                created_at=now,
            ),
        )

    quota_svc = QuotaService()
    principal = [
        AuthenticatedUser(
            id="01ARZ3NDEKTSV4RRFFQ69G5FA1",
            email="quota@example.com",
            name="Quota User",
            plan_id="free",
        )
    ]

    app = FastAPI()
    register_exception_handlers(app)
    app.state.session_factory = session_factory
    app.include_router(usage_router)
    app.include_router(uploads_router)
    app.dependency_overrides[get_current_user] = lambda: principal[0]
    app.dependency_overrides[get_app_settings] = lambda: cfg

    @app.post("/v1/tasks", status_code=201)
    async def create_task_stub(
        req: CreateTaskRequest,
        cur_user: AuthenticatedUser = Depends(get_current_user),  # noqa: B008
        db_uow: UnitOfWork = Depends(get_uow),  # noqa: B008
    ) -> dict[str, Any]:
        budget = req.budget.max_usd if req.budget else Decimal("1.00")
        await quota_svc.check_can_start_task(
            db_uow,
            user_id=cur_user.id,
            requested_budget_usd=budget,
            plan_id=cur_user.plan_id,
            now=now,
        )
        return {"ok": True}

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        # 1. Free plan has 2 active tasks -> 3rd rejected with 429.
        conc_res = await client.post(
            "/v1/tasks", json={"prompt": "Run third concurrent task"}
        )
        assert conc_res.status_code == 429
        assert conc_res.json()["code"] == "QUOTA_CONCURRENT_LIMIT"

        # 2. Finish one task so active_tasks == 1; $4.60 + $1.00 > $5.00 -> 402.
        async with UnitOfWork(session_factory=session_factory) as uow:
            await uow.tasks.transition(
                t1.id,
                expected_from=pytest.importorskip(
                    "packages.contracts.task"
                ).TaskStatus.running,
                target=pytest.importorskip("packages.contracts.task").TaskStatus.done,
            )

        bud_res = await client.post(
            "/v1/tasks", json={"prompt": "Exceed monthly budget"}
        )
        assert bud_res.status_code == 402
        assert bud_res.json()["code"] == "QUOTA_EXCEEDED"

        # 3. Free plan upload > 10 MiB is rejected with 402 QUOTA_EXCEEDED.
        up_res = await client.post(
            "/v1/uploads",
            json={
                "filename": "large.pdf",
                "mime": "application/pdf",
                "size": 12 * 1024 * 1024,
            },
        )
        assert up_res.status_code == 402
        assert up_res.json()["code"] == "QUOTA_EXCEEDED"

        # 4. Upgrade user to 'pro' via BillingService -> task and 12 MiB upload pass!
        billing = BillingService()
        async with UnitOfWork(session_factory=session_factory) as uow:
            await billing.process_webhook_event(
                uow,
                BillingWebhookEvent(
                    event_id="evt_pro_upgrade",
                    user_id=UserId(principal[0].id),
                    plan_id="pro",
                    status="active",
                ),
            )
        principal[0] = AuthenticatedUser(
            id=principal[0].id,
            email=principal[0].email,
            name=principal[0].name,
            plan_id="pro",
        )
        assert (
            await client.post("/v1/tasks", json={"prompt": "Pro task succeeds"})
        ).status_code == 201
        assert (
            await client.post(
                "/v1/uploads",
                json={
                    "filename": "large.pdf",
                    "mime": "application/pdf",
                    "size": 12 * 1024 * 1024,
                },
            )
        ).status_code == 201

    await engine.dispose()
