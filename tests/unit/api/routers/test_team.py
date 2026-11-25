"""Unit tests for apps.api.routers.team including IDOR isolation checks."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import packages.db.models.agent_run  # noqa: F401
from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.team import router as team_router
from packages.contracts.multi import AgentRunStatus
from packages.db import Base
from packages.db.models.task import TaskModel
from packages.db.models.user import UserModel
from packages.db.repositories.agent_run_repo import AgentRunRepository
from packages.db.unit_of_work import UnitOfWork


@pytest.fixture
async def team_api_ctx() -> AsyncIterator[dict[str, Any]]:
    """Build isolated team router FastAPI app backed by in-memory SQLite."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    owner = AuthenticatedUser(
        id="usr_01OWNER0000000000000001",
        email="owner@example.com",
        name="Owner",
    )
    other = AuthenticatedUser(
        id="usr_01OTHER0000000000000002",
        email="other@example.com",
        name="Other",
    )
    task_id = "tsk_01TEAM00000000000000001"

    async with factory() as seed:
        seed.add_all(
            [
                UserModel(id=owner.id, email=owner.email, name=owner.name),
                UserModel(id=other.id, email=other.email, name=other.name),
                TaskModel(
                    id=task_id,
                    user_id=owner.id,
                    title="Multi-agent research",
                    prompt="Research and code",
                ),
            ]
        )
        await seed.flush()
        repo = AgentRunRepository(seed)
        root = await repo.create_run(
            task_id=task_id,
            role="planner",
            state=AgentRunStatus.completed,
            cost=Decimal("0.050000"),
        )
        await repo.create_run(
            task_id=task_id,
            parent_id=root.id,
            role="researcher",
            state=AgentRunStatus.running,
            cost=Decimal("0.120000"),
        )
        await repo.upsert_blackboard_entry(
            task_id=task_id,
            key="market_size",
            author_role="researcher",
            value_ref="artifact://market_size.json",
        )
        await seed.commit()

    active_user: list[AuthenticatedUser] = [owner]
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(team_router)

    async def _uow_override() -> AsyncIterator[UnitOfWork]:
        async with UnitOfWork(session_factory=factory) as uow:
            yield uow

    app.dependency_overrides[get_uow] = _uow_override
    app.dependency_overrides[get_current_user] = lambda: active_user[0]

    try:
        yield {
            "app": app,
            "owner": owner,
            "other": other,
            "active_user": active_user,
            "task_id": task_id,
        }
    finally:
        await engine.dispose()


async def test_team_endpoints_return_tree_and_block_idor(
    team_api_ctx: dict[str, Any],
    async_client_factory: Callable[[Any], Any],
) -> None:
    """Owner reads team tree & blackboard; non-owner receives 404 (IDOR blocked)."""
    app = team_api_ctx["app"]
    task_id = team_api_ctx["task_id"]
    active_user = team_api_ctx["active_user"]

    async with async_client_factory(app) as client:
        team_res = await client.get(f"/v1/tasks/{task_id}/team")
        assert team_res.status_code == 200
        body = team_res.json()
        assert len(body["nodes"]) == 2
        assert Decimal(body["total_cost_usd"]) == Decimal("0.170000")

        bb_res = await client.get(f"/v1/tasks/{task_id}/blackboard")
        assert bb_res.status_code == 200
        assert bb_res.json()["entries"][0]["key"] == "market_size"

        active_user[0] = team_api_ctx["other"]
        idor_team = await client.get(f"/v1/tasks/{task_id}/team")
        assert idor_team.status_code == 404

        idor_bb = await client.get(f"/v1/tasks/{task_id}/blackboard")
        assert idor_bb.status_code == 404
