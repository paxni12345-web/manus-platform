"""Unit tests for apps/api/routers/credits.py (balance vs ledger, IDOR, imports)."""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from apps.api.deps import AuthenticatedUser, get_current_user
from apps.api.middleware.error_handler import register_exception_handlers
from apps.api.routers.credits import router
from packages.contracts.billing import LedgerEntry, LedgerKind, net_ledger_delta

_FORBIDDEN_IMPORTS = (
    "packages.agent_core",
    "packages.tools",
    "packages.llm",
    "packages.context",
    "packages.sandbox",
)


def test_credits_router_has_no_forbidden_imports() -> None:
    src = Path("apps/api/routers/credits.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(_FORBIDDEN_IMPORTS)
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith(_FORBIDDEN_IMPORTS)


def test_credits_balance_matches_ledger_and_enforces_idor() -> None:
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)

    entries = [
        LedgerEntry(owner="user_a", kind=LedgerKind.grant, amount=Decimal("100.00")),
        LedgerEntry(
            owner="user_a", kind=LedgerKind.hold, amount=Decimal("25.00"), ref="hold:h1"
        ),
        LedgerEntry(
            owner="user_a",
            kind=LedgerKind.release,
            amount=Decimal("10.00"),
            ref="hold:h1",
        ),
        LedgerEntry(
            owner="user_a",
            kind=LedgerKind.consume,
            amount=Decimal("15.00"),
            ref="hold:h1",
        ),
        LedgerEntry(owner="user_b", kind=LedgerKind.grant, amount=Decimal("500.00")),
    ]
    app.state.credit_ledger_store = entries

    current = {"user": AuthenticatedUser(id="user_a", email="a@test", name="A")}
    app.dependency_overrides[get_current_user] = lambda: current["user"]
    client = TestClient(app)

    bal_resp = client.get("/v1/credits")
    assert bal_resp.status_code == 200
    bal_data = bal_resp.json()
    expected_avail = net_ledger_delta([e for e in entries if e.owner == "user_a"])
    assert Decimal(bal_data["available"]) == expected_avail == Decimal("70.00")
    assert Decimal(bal_data["held"]) == Decimal("0")

    ledger_resp = client.get("/v1/credits/ledger")
    assert ledger_resp.status_code == 200
    ledger_data = ledger_resp.json()
    assert ledger_data["count"] == 4
    assert all(item["owner"] == "user_a" for item in ledger_data["items"])
    assert Decimal(ledger_data["net_delta"]) == Decimal("70.00")

    topup_resp = client.post("/v1/credits/topup", json={"credits": "250"})
    assert topup_resp.status_code == 200
    assert topup_resp.json()["owner"] == "user_a"
    assert "checkout.stripe.test" in topup_resp.json()["url"]

    # IDOR check: user_b only sees user_b's balance & ledger
    current["user"] = AuthenticatedUser(id="user_b", email="b@test", name="B")
    bal_b = client.get("/v1/credits").json()
    assert Decimal(bal_b["available"]) == Decimal("500.00")
    ledger_b = client.get("/v1/credits/ledger").json()
    assert ledger_b["count"] == 1
