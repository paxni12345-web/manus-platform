"""Unit tests for admin_costs router: exact Decimal sums match ledger and anomalies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from apps.api.deps import AuthenticatedUser, get_current_user, get_uow
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.admin_costs import router


@dataclass
class FakeUsageRow:
    id: str
    user_id: str
    model: str | None
    amount_usd: Decimal
    created_at: datetime


class StubUsageUoW:
    def __init__(self, rows: list[FakeUsageRow]) -> None:
        self._rows = rows
        self.usage = self

    async def list(self, **_kw: Any) -> list[FakeUsageRow]:
        return list(self._rows)


@pytest.mark.asyncio
async def test_admin_costs_sums_match_ledger_and_detect_anomalies() -> None:
    rows = [
        FakeUsageRow(
            id="u1",
            user_id="usr_1",
            model="gpt-5",
            amount_usd=Decimal("0.125000"),
            created_at=datetime(2026, 11, 24, 12, 0, tzinfo=UTC),
        ),
        FakeUsageRow(
            id="u2",
            user_id="usr_1",
            model="claude-sonnet",
            amount_usd=Decimal("0.250000"),
            created_at=datetime(2026, 11, 24, 15, 0, tzinfo=UTC),
        ),
        FakeUsageRow(
            id="u3",
            user_id="usr_2",
            model="gpt-5",
            amount_usd=Decimal("15.625000"),
            created_at=datetime(2026, 11, 25, 9, 0, tzinfo=UTC),
        ),
    ]
    uow = StubUsageUoW(rows)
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
    app.dependency_overrides[get_current_user] = lambda: current[0]
    app.dependency_overrides[get_uow] = lambda: uow

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://localhost:8000"
    ) as client:
        assert (await client.get("/v1/admin/costs")).status_code == 403

        current[0] = admin
        resp = await client.get("/v1/admin/costs")
        assert resp.status_code == 200
        body = resp.json()

        expected_total = sum((r.amount_usd for r in rows), Decimal("0"))
        assert Decimal(body["total_usd"]) == expected_total
        assert sum(Decimal(v) for v in body["by_model"].values()) == expected_total
        assert sum(Decimal(v) for v in body["by_user"].values()) == expected_total
        assert sum(Decimal(v) for v in body["by_day"].values()) == expected_total

        anom_resp = await client.get("/v1/admin/costs/anomalies?threshold_usd=10")
        assert anom_resp.status_code == 200
        anomalies = anom_resp.json()["anomalies"]
        assert any(a["dimension"] == "user" and a["key"] == "usr_2" for a in anomalies)
        assert any(
            a["dimension"] == "day" and a["key"] == "2026-11-25" for a in anomalies
        )
