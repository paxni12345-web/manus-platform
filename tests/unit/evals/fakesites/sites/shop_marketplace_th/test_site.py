"""Unit tests for the shop_marketplace_th (LannaBazaar) fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites import FaultConfig
from evals.fakesites.sites.shop_marketplace_th.server import (
    create_app,
    create_server,
)


def test_http_server_vendors_coupon_order_review() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        r_vendors = httpx.get(f"{base_url}/api/vendors", timeout=5.0)
        assert r_vendors.status_code == 200
        assert len(r_vendors.json()["vendors"]) == 3

        r_coupon = httpx.post(
            f"{base_url}/api/coupon/apply", json={"code": "LANNA10"}, timeout=5.0
        )
        assert r_coupon.status_code == 200
        assert r_coupon.json()["discount_pct"] == 10

        r_order = httpx.post(
            f"{base_url}/api/order",
            json={"vendor_id": "V-CM01", "qty": 2},
            timeout=5.0,
        )
        assert r_order.status_code == 200
        assert r_order.json()["discount_pct"] == 10

        r_rev = httpx.post(
            f"{base_url}/api/review",
            json={"vendor_id": "V-LP02", "rating": 5, "comment": "งานสวยมาก"},
            timeout=5.0,
        )
        assert r_rev.status_code == 200
        assert r_rev.json()["reviews_count"] == 1

        snap = server.app.inspector.snapshot()
        assert snap["values"]["applied_coupon"] == "LANNA10"
        assert snap["values"]["reviews_count"] == 1
        assert len(snap["submissions"]) == 2
    finally:
        server.stop()


def test_fault_injection_and_dom_traits() -> None:
    app_dom = create_app(
        faults=FaultConfig(seed=11, mutate_dom=True, cookie_banner=True)
    )
    html = app_dom.dispatch("GET", "/").body
    assert 'data-dom-id="s11-' in html
    assert 'id="fake-cookie-banner"' in html

    server = create_server(faults=FaultConfig(seed=11, random_500_rate=1.0))
    base_url = server.start()
    try:
        r_err = httpx.get(f"{base_url}/flow", timeout=5.0)
        assert r_err.status_code == 500
    finally:
        server.stop()


def test_seed_determinism_and_scenarios_yaml() -> None:
    app1 = create_app(seed=99)
    app2 = create_app(seed=99)
    assert (
        app1.dispatch("GET", "/api/vendors").body
        == app2.dispatch("GET", "/api/vendors").body
    )

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/shop_marketplace_th/scenarios.yaml"
    )
    doc = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert doc["site_id"] == "shop_marketplace_th"
    assert doc["brand"] == "LannaBazaar"
    assert len(doc["scenarios"]) >= 3
