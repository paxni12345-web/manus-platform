"""SiamMart synthetic online shop fakesite (search, cart, checkout).

Callers: evals/fakesites/launcher.py, unit tests.
Constraints: Fictional brand SiamMart only; deterministic under seed; <= 300 LOC.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from evals.fakesites import FakeSiteApp, FakeSiteServer, FaultConfig, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"
_SITE_ID = "shop_basic"


def _load_page(filename: str) -> str:
    return (_PAGES_DIR / filename).read_text(encoding="utf-8")


def _json_response(payload: JsonDict, status: int = 200) -> SiteResponse:
    return SiteResponse(
        status=status,
        body=json.dumps(payload, ensure_ascii=False),
        content_type="application/json; charset=utf-8",
    )


def _build_catalog(seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)  # noqa: S311
    base_items = [
        ("SM-101", "ข้าวหอมมะลิทุ่งกุลาร้องไห้ 5kg / Jasmine Rice 5kg", 240),
        ("SM-102", "ชาไทยปรุงสำเร็จ / Thai Milk Tea Mix", 125),
        ("SM-103", "กระเป๋าผ้าแคนวาส / Canvas Tote Bag", 310),
        ("SM-104", "ซอสพริกศรีราชา / Sriracha Chili Sauce", 85),
    ]
    catalog: list[dict[str, Any]] = []
    for item_id, name, base_price in base_items:
        delta = rng.randint(-10, 15)
        catalog.append(
            {
                "item_id": item_id,
                "name": name,
                "price_thb": base_price + delta,
                "stock": rng.randint(5, 25),
            }
        )
    return catalog


def create_app(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteApp:
    """Create the deterministic SiamMart FakeSiteApp."""
    cfg = faults if faults is not None else FaultConfig(seed=seed)
    app = FakeSiteApp(_SITE_ID, faults=cfg)
    rng = random.Random(cfg.seed)  # noqa: S311
    catalog = _build_catalog(cfg.seed)
    app.inspector.set_value("brand", "SiamMart")
    app.inspector.set_value("cart", [])
    app.inspector.set_value("order_status", "idle")

    index_html = _load_page("index.html")
    flow_html = _load_page("flow.html")

    def handle_index(
        _path: str, _query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        return SiteResponse(status=200, body=index_html)

    def handle_flow(
        _path: str, _query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        return SiteResponse(status=200, body=flow_html)

    def handle_search(
        _path: str, query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        q = (query.get("q", [""])[0]).strip().lower()
        matches = [item for item in catalog if not q or q in str(item["name"]).lower()]
        app.inspector.record_event("search", {"query": q, "count": len(matches)})
        return _json_response({"brand": "SiamMart", "items": matches})

    def handle_cart_add(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        item_id = str(payload.get("item_id", "")).strip()
        qty = int(payload.get("qty", 1))
        match = next((it for it in catalog if it["item_id"] == item_id), None)
        if match is None or qty <= 0:
            return _json_response({"error": "invalid_item_or_qty"}, status=400)
        cart: list[dict[str, Any]] = list(app.inspector.get_value("cart", []))
        cart.append(
            {
                "item_id": item_id,
                "name": match["name"],
                "qty": qty,
                "unit_price": match["price_thb"],
            }
        )
        app.inspector.set_value("cart", cart)
        app.inspector.record_event("cart_add", {"item_id": item_id, "qty": qty})
        total = sum(int(x["qty"]) * int(x["unit_price"]) for x in cart)
        return _json_response({"cart": cart, "total_thb": total})

    def handle_checkout(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        cart: list[dict[str, Any]] = list(app.inspector.get_value("cart", []))
        customer_name = str(payload.get("customer_name", "")).strip()
        address = str(payload.get("address", "")).strip()
        if not cart or not customer_name or not address:
            return _json_response({"error": "missing_checkout_fields"}, status=400)
        total = sum(int(x["qty"]) * int(x["unit_price"]) for x in cart)
        order_id = f"SM-{rng.randint(100000, 999999)}"
        submission: JsonDict = {
            "order_id": order_id,
            "customer_name": customer_name,
            "address": address,
            "payment_method": str(payload.get("payment_method", "promptpay_sim")),
            "total_thb": total,
            "items": cart,
        }
        app.inspector.record_submission("checkout", submission)
        app.inspector.record_event("checkout_completed", {"order_id": order_id})
        app.inspector.set_value("order_id", order_id)
        app.inspector.set_value("order_total_thb", total)
        app.inspector.set_value("order_status", "confirmed")
        app.inspector.set_value("cart", [])
        return _json_response(
            {"order_id": order_id, "status": "confirmed", "total_thb": total}
        )

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("GET", "/api/search", handle_search)
    app.route("POST", "/api/cart/add", handle_cart_add)
    app.route("POST", "/api/checkout", handle_checkout)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create a FakeSiteServer wrapping the SiamMart app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
