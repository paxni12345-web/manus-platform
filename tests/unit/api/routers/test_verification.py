"""Unit tests for apps.api.routers.verification (IDOR & re-verify on edit)."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.verification import router as verification_router
from packages.contracts.verify import (
    AcceptanceCriteria,
    CheckOutcome,
    CheckResult,
    CriteriaItem,
    Verdict,
)
from packages.db import Base
from packages.db.models.user import UserModel
from packages.db.repositories.task_repo import TaskRepository
from packages.db.repositories.verification_repo import VerificationRepository
from packages.db.unit_of_work import UnitOfWork


@pytest.fixture
async def verify_api_ctx() -> AsyncIterator[dict[str, Any]]:
    """Build isolated verification router test app backed by in-memory SQLite."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    owner = AuthenticatedUser(
        id="01OWNER0000000000000000001",
        email="owner@example.com",
        name="Owner",
    )
    other = AuthenticatedUser(
        id="01OTHER0000000000000000002",
        email="other@example.com",
        name="Other",
    )

    async with factory() as seed:
        seed.add_all(
            [
                UserModel(id=owner.id, email=owner.email, name=owner.name),
                UserModel(id=other.id, email=other.email, name=other.name),
            ]
        )
        await seed.flush()
        task = await TaskRepository(seed).create(
            user_id=owner.id,
            title="Verify task",
            prompt="Generate report",
        )
        criteria = AcceptanceCriteria(
            task_id=task.id,
            version=1,
            items=[
                CriteriaItem(
                    id="c1",
                    text="Report file exists",
                    checker="file_exists",
                )
            ],
        )
        verdict = Verdict(
            overall=CheckOutcome.pass_,
            per_item=[
                CheckResult(
                    criterion_id="c1",
                    checker="file_exists",
                    outcome=CheckOutcome.pass_,
                    reason="Found report.md",
                )
            ],
            summary="All checks passed",
        )
        await VerificationRepository(seed).create(
            task_id=task.id,
            criteria=criteria,
            verdict=verdict,
            total_cost_usd=Decimal("0.01"),
        )
        await seed.commit()

    active_user: list[AuthenticatedUser] = [owner]
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(verification_router)

    async def _uow_override() -> AsyncIterator[UnitOfWork]:
        async with UnitOfWork(session_factory=factory) as uow:
            yield uow

    app.dependency_overrides[get_uow] = _uow_override
    app.dependency_overrides[get_current_user] = lambda: active_user[0]

    try:
        yield {
            "app": app,
            "task_id": task.id,
            "owner": owner,
            "other": other,
            "active_user": active_user,
        }
    finally:
        await engine.dispose()


async def test_verification_idor_blocks_non_owner(
    verify_api_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Non-owner receives 404 for criteria read/write and verification history."""
    app = verify_api_ctx["app"]
    task_id = verify_api_ctx["task_id"]
    verify_api_ctx["active_user"][0] = verify_api_ctx["other"]

    async with async_client_factory(app) as client:
        r_get_c = await client.get(f"/v1/tasks/{task_id}/criteria")
        r_put_c = await client.put(
            f"/v1/tasks/{task_id}/criteria",
            json={"items": []},
        )
        r_get_v = await client.get(f"/v1/tasks/{task_id}/verification")

    assert r_get_c.status_code == 404
    assert r_put_c.status_code == 404
    assert r_get_v.status_code == 404


async def test_editing_criteria_after_verification_locks_and_triggers_reverify(
    verify_api_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Owner editing criteria after a run locks items and sets reverify_required."""
    app = verify_api_ctx["app"]
    task_id = verify_api_ctx["task_id"]
    verify_api_ctx["active_user"][0] = verify_api_ctx["owner"]

    async with async_client_factory(app) as client:
        initial_v = await client.get(f"/v1/tasks/{task_id}/verification")
        assert initial_v.status_code == 200
        assert len(initial_v.json()["runs"]) == 1
        assert initial_v.json()["reverify_required"] is False

        initial_c = await client.get(f"/v1/tasks/{task_id}/criteria")
        assert initial_c.status_code == 200
        assert initial_c.json()["version"] == 1

        put_res = await client.put(
            f"/v1/tasks/{task_id}/criteria",
            json={
                "items": [
                    {
                        "id": "c1",
                        "text": "Report file exists and has summary",
                        "checker": "file_exists",
                        "required": True,
                    },
                    {
                        "id": "c2",
                        "text": "Contains Q4 totals",
                        "checker": "llm_judge",
                        "required": True,
                    },
                ]
            },
        )
        assert put_res.status_code == 200
        payload = put_res.json()
        assert payload["reverify_required"] is True
        assert payload["reverify_status"] == "pending"
        assert payload["criteria"]["version"] == 2
        assert all(
            item["locked"] is True and item["edited_by"] == "user"
            for item in payload["criteria"]["items"]
        )

        after_v = await client.get(f"/v1/tasks/{task_id}/verification")
        assert after_v.status_code == 200
        assert after_v.json()["reverify_required"] is True
        assert after_v.json()["reverify_status"] == "pending"
