"""Unit tests for the gov_form_th (ThaiGovSim) fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites import FaultConfig
from evals.fakesites.sites.gov_form_th.server import create_app, create_server


def test_http_server_multistep_gov_form() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        r_early = httpx.post(
            f"{base_url}/api/submit", json={"confirm": True}, timeout=5.0
        )
        assert r_early.status_code == 400

        r_s1 = httpx.post(
            f"{base_url}/api/step1",
            json={
                "citizen_id": "1100100200301",
                "full_name": "Niran Srisai",
                "province": "Chiang Mai",
            },
            timeout=5.0,
        )
        assert r_s1.status_code == 200
        assert r_s1.json()["status"] == "step1_saved"

        r_att = httpx.post(
            f"{base_url}/api/attach",
            json={
                "doc_type": "house_registration",
                "filename": "tabien_baan.pdf",
                "size_bytes": 4096,
            },
            timeout=5.0,
        )
        assert r_att.status_code == 200
        assert r_att.json()["total_docs"] == 1

        r_fin = httpx.post(
            f"{base_url}/api/submit", json={"confirm": True}, timeout=5.0
        )
        assert r_fin.status_code == 200
        assert r_fin.json()["status"] == "submitted"

        snap = server.app.inspector.snapshot()
        assert snap["values"]["application_status"] == "submitted"
        assert len(snap["submissions"]) == 3
    finally:
        server.stop()


def test_fault_injection_and_dom_traits() -> None:
    app_dom = create_app(
        faults=FaultConfig(seed=3, mutate_dom=True, cookie_banner=True)
    )
    html = app_dom.dispatch("GET", "/flow").body
    assert 'data-dom-id="s3-' in html
    assert 'id="fake-cookie-banner"' in html

    server = create_server(faults=FaultConfig(seed=3, random_500_rate=1.0))
    base_url = server.start()
    try:
        r_err = httpx.get(f"{base_url}/", timeout=5.0)
        assert r_err.status_code == 500
    finally:
        server.stop()


def test_seed_determinism_and_scenarios_yaml() -> None:
    def run_flow(seed: int) -> str:
        app = create_app(seed=seed)
        app.dispatch(
            "POST",
            "/api/step1",
            {"citizen_id": "1100100200301", "full_name": "A"},
        )
        app.dispatch(
            "POST",
            "/api/attach",
            {"doc_type": "id", "filename": "id.pdf", "size_bytes": 100},
        )
        return app.dispatch("POST", "/api/submit", {"confirm": True}).body

    assert run_flow(55) == run_flow(55)

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/gov_form_th/scenarios.yaml"
    )
    doc = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert doc["site_id"] == "gov_form_th"
    assert doc["brand"] == "ThaiGovSim"
    assert len(doc["scenarios"]) >= 3
