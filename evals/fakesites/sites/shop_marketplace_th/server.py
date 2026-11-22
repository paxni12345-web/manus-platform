"""LannaBazaar synthetic Thai marketplace fakesite (multi-vendor, coupons, reviews).

Callers: evals/fakesites/launcher.py, unit tests.
Constraints: Fictional brand LannaBazaar only; deterministic under seed; <= 300 LOC.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from evals.fakesites import FakeSiteApp, FakeSiteServer, FaultConfig, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"
_SITE_ID = "shop_marketplace_th"


def _load_page(filename: str) -> str:
    return (_PAGES_DIR / filename).read_text(encoding="utf-8")


def _json_response(payload: JsonDict, status: int = 200) -> SiteResponse:
    return SiteResponse(
        status=status,
        body=json.dumps(payload, ensure_ascii=False),
        content_type="application/json; charset=utf-8",
    )


def _build_vendors(seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)  # noqa: S311
    return [
        {
            "vendor_id": "V-CM01",
            "shop_name": "ChiangMai Crafts Studio",
            "item_id": "LB-201",
            "item_name": "ร่มกระดาษสาทำมือ / Saa Paper Umbrella",
            "price_thb": 420 + rng.randint(0, 30),
        },
        {
            "vendor_id": "V-LP02",
            "shop_name": "Lampang Ceramic House",
            "item_id": "LB-202",
            "item_name": "ชามเซรามิกลายไก่ / Rooster Ceramic Bowl",
            "price_thb": 180 + rng.randint(0, 20),
        },
        {
            "vendor_id": "V-CR03",
            "shop_name": "DoiTea Collective",
            "item_id": "LB-203",
            "item_name": "ชาอู่หลงดอยแม่สลอง / Doi Mae Salong Oolong",
            "price_thb": 290 + rng.randint(0, 25),
        },
    ]


def create_app(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteApp:
    """Create the deterministic LannaBazaar FakeSiteApp."""
    cfg = faults if faults is not None else FaultConfig(seed=seed)
    app = FakeSiteApp(_SITE_ID, faults=cfg)
    rng = random.Random(cfg.seed)  # noqa: S311
    vendors = _build_vendors(cfg.seed)
    coupons: dict[str, int] = {"LANNA10": 10, "BIZ20": 20}

    app.inspector.set_value("brand", "LannaBazaar")
    app.inspector.set_value("applied_coupon", None)
    app.inspector.set_value("discount_pct", 0)
    app.inspector.set_value("reviews_count", 0)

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

    def handle_vendors(
        _path: str, query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        vendor_id = (query.get("vendor_id", [""])[0]).strip()
        items = [v for v in vendors if not vendor_id or v["vendor_id"] == vendor_id]
        app.inspector.record_event("vendors_list", {"count": len(items)})
        return _json_response({"brand": "LannaBazaar", "vendors": items})

    def handle_coupon(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        code = str(payload.get("code", "")).strip().upper()
        if code not in coupons:
            app.inspector.record_event("coupon_rejected", {"code": code})
            return _json_response({"error": "invalid_coupon"}, status=400)
        pct = coupons[code]
        app.inspector.set_value("applied_coupon", code)
        app.inspector.set_value("discount_pct", pct)
        app.inspector.record_event("coupon_applied", {"code": code, "pct": pct})
        return _json_response({"code": code, "discount_pct": pct})

    def handle_order(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        vendor_id = str(payload.get("vendor_id", "")).strip()
        qty = int(payload.get("qty", 1))
        vendor = next((v for v in vendors if v["vendor_id"] == vendor_id), None)
        if vendor is None or qty <= 0:
            return _json_response({"error": "invalid_vendor_or_qty"}, status=400)
        discount_pct = int(app.inspector.get_value("discount_pct", 0))
        gross = int(vendor["price_thb"]) * qty
        net = gross - (gross * discount_pct // 100)
        order_id = f"LB-{rng.randint(100000, 999999)}"
        app.inspector.record_submission(
            "marketplace_order",
            {
                "order_id": order_id,
                "vendor_id": vendor_id,
                "qty": qty,
                "discount_pct": discount_pct,
                "net_thb": net,
            },
        )
        app.inspector.set_value("order_id", order_id)
        app.inspector.set_value("order_total_thb", net)
        app.inspector.record_event("order_placed", {"order_id": order_id})
        return _json_response(
            {"order_id": order_id, "net_thb": net, "discount_pct": discount_pct}
        )

    def handle_review(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        vendor_id = str(payload.get("vendor_id", "")).strip()
        rating = int(payload.get("rating", 0))
        comment = str(payload.get("comment", "")).strip()
        if not vendor_id or not (1 <= rating <= 5) or not comment:
            return _json_response({"error": "invalid_review"}, status=400)
        app.inspector.record_submission(
            "vendor_review",
            {"vendor_id": vendor_id, "rating": rating, "comment": comment},
        )
        count = int(app.inspector.get_value("reviews_count", 0)) + 1
        app.inspector.set_value("reviews_count", count)
        app.inspector.record_event("review_posted", {"vendor_id": vendor_id})
        return _json_response({"status": "published", "reviews_count": count})

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("GET", "/api/vendors", handle_vendors)
    app.route("POST", "/api/coupon/apply", handle_coupon)
    app.route("POST", "/api/order", handle_order)
    app.route("POST", "/api/review", handle_review)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create a FakeSiteServer wrapping the LannaBazaar app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
