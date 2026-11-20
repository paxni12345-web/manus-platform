"""Unit tests for GET /v1/usage router verifying quota and cost aggregation."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.usage import router
from packages.contracts.common import TaskId, UserId
from packages.contracts.usage import UsageKind, UsageRecord


class StubUsageUoW:
    def __init__(self, records: list[UsageRecord]) -> None:
        self._records = records
        self.usage = self
        self.tasks = self
        self.users = self

    async def list_by_user(self, user_id: str) -> list[UsageRecord]:
        return [r for r in self._records if r.user_id == user_id]

    async def sum_month(
        self,
        user_id: str,
        *,
        year: int | None = None,
        month: int | None = None,
        now: datetime | None = None,
    ) -> Decimal:
        _ = (year, month, now)
        return sum(
            (r.cost_usd for r in self._records if r.user_id == user_id), Decimal("0")
        )

    async def count_active_by_user(self, user_id: str) -> int:
        _ = user_id
        return 2


@pytest.mark.asyncio
async def test_get_usage_returns_exact_quota_and_per_model_tool_breakdown() -> None:
    records = [
        UsageRecord(
            id="u1",
            user_id=UserId("usr_alice"),
            task_id=TaskId("tsk_1"),
            kind=UsageKind.llm,
            model="claude-sonnet-4-6",
            tokens_in=1200,
            tokens_out=400,
            cost_usd=Decimal("0.250000"),
            created_at=datetime(2026, 11, 15, 8, 0, tzinfo=UTC),
        ),
        UsageRecord(
            id="u2",
            user_id=UserId("usr_alice"),
            task_id=TaskId("tsk_1"),
            kind=UsageKind.llm,
            model="claude-haiku-4-5",
            tokens_in=800,
            tokens_out=200,
            cost_usd=Decimal("0.050000"),
            created_at=datetime(2026, 11, 15, 8, 5, tzinfo=UTC),
        ),
        UsageRecord(
            id="u3",
            user_id=UserId("usr_alice"),
            task_id=TaskId("tsk_2"),
            kind=UsageKind.tool,
            tool="web_search",
            cost_usd=Decimal("0.020000"),
            created_at=datetime(2026, 11, 15, 9, 0, tzinfo=UTC),
        ),
        UsageRecord(
            id="u_other",
            user_id=UserId("usr_bob"),
            task_id=TaskId("tsk_9"),
            kind=UsageKind.llm,
            model="claude-opus-4-6",
            cost_usd=Decimal("9.990000"),
            created_at=datetime(2026, 11, 15, 9, 0, tzinfo=UTC),
        ),
    ]
    uow = StubUsageUoW(records)
    principal = AuthenticatedUser(
        id="usr_alice", email="alice@example.com", name="Alice", plan_id="pro"
    )

    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: principal
    app.dependency_overrides[get_uow] = lambda: uow

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        resp = await client.get("/v1/usage", params={"tz": "Asia/Bangkok"})
        assert resp.status_code == 200
        data = resp.json()

        assert data["quota"]["user_id"] == "usr_alice"
        assert data["quota"]["plan_name"] == "pro"
        assert Decimal(str(data["quota"]["monthly_limit_usd"])) == Decimal("50.00")
        assert Decimal(str(data["quota"]["monthly_used_usd"])) == Decimal("0.320000")
        assert data["quota"]["active_tasks"] == 2

        bd = data["breakdown"]
        assert Decimal(str(bd["total_usd"])) == Decimal("0.320000")
        assert Decimal(str(bd["per_model"]["claude-sonnet-4-6"])) == Decimal("0.250000")
        assert Decimal(str(bd["per_model"]["claude-haiku-4-5"])) == Decimal("0.050000")
        assert Decimal(str(bd["per_tool"]["web_search"])) == Decimal("0.020000")
        assert bd["total_tokens_in"] == 2000
        assert bd["total_tokens_out"] == 600
