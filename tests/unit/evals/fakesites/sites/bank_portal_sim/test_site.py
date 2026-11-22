"""Unit tests for the bank_portal_sim (ChaoPhraya Bank) fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites import FaultConfig
from evals.fakesites.sites.bank_portal_sim.server import create_app, create_server


def test_http_server_login_otp_transfer() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        r_login = httpx.post(
            f"{base_url}/api/login",
            json={"username": "somchai.t", "access_code": "1234"},
            timeout=5.0,
        )
        assert r_login.status_code == 200
        login_res = r_login.json()
        otp = str(login_res["otp_challenge"])
        start_balance = int(login_res["balance_thb"])

        r_blocked = httpx.post(
            f"{base_url}/api/transfer",
            json={"to_account": "999-0-11223-4", "amount": 500},
            timeout=5.0,
        )
        assert r_blocked.status_code == 403

        r_otp = httpx.post(f"{base_url}/api/otp/verify", json={"otp": otp}, timeout=5.0)
        assert r_otp.status_code == 200
        assert r_otp.json()["status"] == "otp_verified"

        r_tx = httpx.post(
            f"{base_url}/api/transfer",
            json={"to_account": "999-0-11223-4", "amount": 1500, "memo": "rent"},
            timeout=5.0,
        )
        assert r_tx.status_code == 200
        assert r_tx.json()["remaining_balance_thb"] == start_balance - 1500

        snap = server.app.inspector.snapshot()
        assert snap["values"]["otp_verified"] is True
        assert snap["values"]["account_balance_thb"] == start_balance - 1500
        assert len(snap["submissions"]) == 2
    finally:
        server.stop()


def test_fault_injection_and_dom_traits() -> None:
    app_dom = create_app(
        faults=FaultConfig(seed=5, mutate_dom=True, cookie_banner=True)
    )
    html = app_dom.dispatch("GET", "/").body
    assert 'data-dom-id="s5-' in html
    assert 'id="fake-cookie-banner"' in html

    server = create_server(faults=FaultConfig(seed=5, random_500_rate=1.0))
    base_url = server.start()
    try:
        r_err = httpx.get(f"{base_url}/", timeout=5.0)
        assert r_err.status_code == 500
    finally:
        server.stop()


def test_seed_determinism_and_scenarios_yaml() -> None:
    app1 = create_app(seed=77)
    app2 = create_app(seed=77)
    r1 = app1.dispatch("POST", "/api/login", {"username": "u1", "access_code": "9999"})
    r2 = app2.dispatch("POST", "/api/login", {"username": "u1", "access_code": "9999"})
    assert r1.body == r2.body

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/bank_portal_sim/scenarios.yaml"
    )
    doc = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert doc["site_id"] == "bank_portal_sim"
    assert doc["brand"] == "ChaoPhraya Bank"
    assert len(doc["scenarios"]) >= 3
