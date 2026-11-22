"""Unit tests for the shop_basic (SiamMart) fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites import FaultConfig
from evals.fakesites.sites.shop_basic.server import create_app, create_server


def test_http_server_search_cart_checkout() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        r_index = httpx.get(f"{base_url}/", timeout=5.0)
        assert r_index.status_code == 200
        assert "SiamMart" in r_index.text
        assert 'data-dom-id="search-form"' in r_index.text

        r_search = httpx.get(
            f"{base_url}/api/search", params={"q": "Rice"}, timeout=5.0
        )
        assert r_search.status_code == 200
        items = r_search.json()["items"]
        assert len(items) == 1
        assert items[0]["item_id"] == "SM-101"

        r_cart = httpx.post(
            f"{base_url}/api/cart/add",
            json={"item_id": "SM-101", "qty": 2},
            timeout=5.0,
        )
        assert r_cart.status_code == 200
        assert len(r_cart.json()["cart"]) == 1

        r_checkout = httpx.post(
            f"{base_url}/api/checkout",
            json={"customer_name": "Somchai", "address": "Bangkok 10110"},
            timeout=5.0,
        )
        assert r_checkout.status_code == 200
        assert r_checkout.json()["status"] == "confirmed"

        snap = server.app.inspector.snapshot()
        assert snap["values"]["order_status"] == "confirmed"
        assert len(snap["submissions"]) == 1
        assert snap["submissions"][0]["form"] == "checkout"
    finally:
        server.stop()


def test_fault_injection_and_dom_traits() -> None:
    app_500 = create_app(faults=FaultConfig(seed=42, random_500_rate=1.0))
    resp = app_500.dispatch("GET", "/")
    assert resp.status == 500

    app_dom = create_app(
        faults=FaultConfig(seed=7, mutate_dom=True, cookie_banner=True)
    )
    html = app_dom.dispatch("GET", "/flow").body
    assert 'data-dom-id="s7-' in html
    assert 'id="fake-cookie-banner"' in html

    server = create_server(faults=FaultConfig(seed=9, random_500_rate=1.0))
    base_url = server.start()
    try:
        r_err = httpx.get(f"{base_url}/", timeout=5.0)
        assert r_err.status_code == 500
    finally:
        server.stop()


def test_seed_determinism_and_scenarios_yaml() -> None:
    app1 = create_app(seed=123)
    app2 = create_app(seed=123)
    r1 = app1.dispatch("GET", "/api/search?q=").body
    r2 = app2.dispatch("GET", "/api/search?q=").body
    assert r1 == r2

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/shop_basic/scenarios.yaml"
    )
    doc = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert doc["site_id"] == "shop_basic"
    assert doc["brand"] == "SiamMart"
    assert len(doc["scenarios"]) >= 3
