"""Unit tests for the airline_booking (GarudaAirSim) fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites import FaultConfig
from evals.fakesites.sites.airline_booking.server import create_app, create_server


def test_http_server_flight_search_passenger_and_booking() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        r_flights = httpx.get(
            f"{base_url}/api/flights",
            params={"origin": "BKK", "destination": "CNX"},
            timeout=5.0,
        )
        assert r_flights.status_code == 200
        flights = r_flights.json()["flights"]
        assert len(flights) == 1
        assert flights[0]["flight_id"] == "GA-101"

        r_pax = httpx.post(
            f"{base_url}/api/passenger",
            json={
                "flight_id": "GA-101",
                "full_name": "Kanya Chaiyawat",
                "passport_no": "TH1234567",
            },
            timeout=5.0,
        )
        assert r_pax.status_code == 200
        assert r_pax.json()["status"] == "passenger_saved"

        r_conflict = httpx.post(
            f"{base_url}/api/book",
            json={"seat_no": "1A", "baggage_kg": 20},
            timeout=5.0,
        )
        assert r_conflict.status_code == 409

        r_book = httpx.post(
            f"{base_url}/api/book",
            json={"seat_no": "12A", "baggage_kg": 20},
            timeout=5.0,
        )
        assert r_book.status_code == 200
        assert r_book.json()["status"] == "confirmed"

        snap = server.app.inspector.snapshot()
        assert snap["values"]["booking_status"] == "confirmed"
        assert snap["values"]["seat_no"] == "12A"
        assert len(snap["submissions"]) == 2
    finally:
        server.stop()


def test_fault_injection_and_dom_traits() -> None:
    app_dom = create_app(
        faults=FaultConfig(seed=8, mutate_dom=True, cookie_banner=True)
    )
    html = app_dom.dispatch("GET", "/").body
    assert 'data-dom-id="s8-' in html
    assert 'id="fake-cookie-banner"' in html

    server = create_server(faults=FaultConfig(seed=8, random_500_rate=1.0))
    base_url = server.start()
    try:
        r_err = httpx.get(f"{base_url}/flow", timeout=5.0)
        assert r_err.status_code == 500
    finally:
        server.stop()


def test_seed_determinism_and_scenarios_yaml() -> None:
    app1 = create_app(seed=21)
    app2 = create_app(seed=21)
    assert (
        app1.dispatch("GET", "/api/flights").body
        == app2.dispatch("GET", "/api/flights").body
    )

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/airline_booking/scenarios.yaml"
    )
    doc = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert doc["site_id"] == "airline_booking"
    assert doc["brand"] == "GarudaAirSim"
    assert len(doc["scenarios"]) >= 3
