"""Unit tests for apps/api/routers/billing.py (owner checks, cancel, imports)."""

from __future__ import annotations

import ast
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.billing import router

_FORBIDDEN_IMPORTS = (
    "packages.agent_core",
    "packages.tools",
    "packages.llm",
    "packages.context",
    "packages.sandbox",
)


def test_billing_router_has_no_forbidden_imports() -> None:
    src = Path("apps/api/routers/billing.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(_FORBIDDEN_IMPORTS)
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith(_FORBIDDEN_IMPORTS)


def test_billing_router_owner_isolation_and_cancel_downgrade() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)

    current = {
        "user": AuthenticatedUser(
            id="owner_a", email="a@test", name="A", plan_id="free"
        )
    }
    app.dependency_overrides[get_current_user] = lambda: current["user"]
    client = TestClient(app)

    plans_resp = client.get("/v1/billing/plans")
    assert plans_resp.status_code == 200
    assert any(p["id"] == "pro" for p in plans_resp.json()["plans"])

    # Owner A upgrades to pro via checkout
    co = client.post("/v1/billing/checkout", json={"plan_id": "pro"})
    assert co.status_code == 200
    assert co.json()["owner"] == "owner_a"

    sub_a = client.get("/v1/billing/subscription")
    assert sub_a.status_code == 200
    assert sub_a.json()["owner"] == "owner_a"
    assert sub_a.json()["entitled_plan_id"] == "pro"

    # Owner B must not inherit Owner A's subscription
    current["user"] = AuthenticatedUser(
        id="owner_b", email="b@test", name="B", plan_id="free"
    )
    sub_b = client.get("/v1/billing/subscription")
    assert sub_b.status_code == 200
    assert sub_b.json()["owner"] == "owner_b"
    assert sub_b.json()["entitled_plan_id"] == "free"

    # Owner A cancels -> retains entitlement until period end, then downgrades to free
    current["user"] = AuthenticatedUser(
        id="owner_a", email="a@test", name="A", plan_id="free"
    )
    cancelled = client.post("/v1/billing/subscription/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["cancel_at_period_end"] is True
    assert cancelled.json()["entitled_plan_id"] == "pro"

    # Simulate period end elapsed
    app.state.billing_subscriptions["owner_a"]["current_period_end"] = (
        datetime.now(UTC) - timedelta(seconds=1)
    ).isoformat()
    sub_a_after = client.get("/v1/billing/subscription")
    assert sub_a_after.status_code == 200
    assert sub_a_after.json()["entitled_plan_id"] == "free"

    portal = client.post(
        "/v1/billing/portal", json={"return_url": "https://app.local/billing"}
    )
    assert portal.status_code == 200
    assert portal.json()["owner"] == "owner_a"


def test_billing_production_requires_stripe_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Production mode refuses fake checkout/portal URLs when Stripe is unconfigured."""
    monkeypatch.setenv("APP_ENV", "production")
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        id="owner_prod", email="prod@test", name="Prod"
    )
    client = TestClient(app)

    checkout = client.post("/v1/billing/checkout", json={"plan_id": "pro"})
    assert checkout.status_code == 500
    assert "Stripe" in checkout.json()["message"]

    portal = client.post("/v1/billing/portal", json={})
    assert portal.status_code == 500
    assert "Stripe" in portal.json()["message"]
