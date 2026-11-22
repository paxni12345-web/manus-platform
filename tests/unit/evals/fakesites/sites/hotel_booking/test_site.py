"""Unit tests for AndamanStay hotel_booking fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites.faults import FaultConfig
from evals.fakesites.sites.hotel_booking.server import create_app, create_server


def test_http_server_booking_flow_and_state_inspector() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        index_resp = httpx.get(f"{base_url}/", timeout=5.0)
        assert index_resp.status_code == 200
        assert "AndamanStay" in index_resp.text
        assert 'data-dom-id="hotel-search-form"' in index_resp.text

        flow_resp = httpx.get(f"{base_url}/flow", timeout=5.0)
        assert flow_resp.status_code == 200
        assert 'data-dom-id="booking-form"' in flow_resp.text

        filter_resp = httpx.get(
            f"{base_url}/api/hotels",
            params={"location": "Krabi", "max_price": "3600"},
            timeout=5.0,
        )
        assert filter_resp.status_code == 200
        hotels = filter_resp.json()["hotels"]
        assert all(h["location"] == "Krabi" for h in hotels)

        reserve_resp = httpx.post(
            f"{base_url}/api/reserve",
            json={
                "hotel_id": "h-pearl",
                "guest_name": "Niran S.",
                "checkin": "2026-12-10",
                "nights": 3,
            },
            timeout=5.0,
        )
        assert reserve_resp.status_code == 200
        assert reserve_resp.json()["status"] == "confirmed"

        snap = server.app.inspector.snapshot()
        assert snap["values"]["reserved_hotel"] == "h-pearl"
        assert snap["values"]["reservation_count"] == 1
        assert len(snap["submissions"]) == 1
        assert snap["submissions"][0]["form"] == "room_reservation"
        assert any(e["kind"] == "reservation_confirmed" for e in snap["events"])
    finally:
        server.stop()


def test_fault_injection_modes() -> None:
    app_500 = create_app(faults=FaultConfig(random_500_rate=1.0), seed=42)
    resp_500 = app_500.dispatch("GET", "/")
    assert resp_500.status == 500
    assert app_500.inspector.snapshot()["events"][0]["kind"] == "fault_500"

    app_dom = create_app(
        faults=FaultConfig(mutate_dom=True, cookie_banner=True), seed=7
    )
    resp_dom = app_dom.dispatch("GET", "/")
    assert resp_dom.status == 200
    assert 'data-dom-id="s7-hotel-search-form"' in resp_dom.body
    assert 'id="fake-cookie-banner"' in resp_dom.body


def test_seed_determinism_and_scenarios_yaml() -> None:
    app_a = create_app(seed=99)
    app_b = create_app(seed=99)
    res_a = app_a.dispatch("GET", "/api/hotels")
    res_b = app_b.dispatch("GET", "/api/hotels")
    assert res_a.body == res_b.body

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/hotel_booking/scenarios.yaml"
    )
    data = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert data["site_id"] == "hotel_booking"
    assert data["brand"] == "AndamanStay"
    assert len(data["scenarios"]) >= 3
