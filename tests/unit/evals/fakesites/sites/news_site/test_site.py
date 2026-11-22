"""Unit tests for MekongDailySim news_site fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites.faults import FaultConfig
from evals.fakesites.sites.news_site.server import create_app, create_server


def test_http_server_paywall_unlock_and_inspector() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        index_resp = httpx.get(f"{base_url}/", timeout=5.0)
        assert index_resp.status_code == 200
        assert "MekongDailySim" in index_resp.text
        assert 'data-dom-id="news-mock-ad-banner"' in index_resp.text

        flow_resp = httpx.get(f"{base_url}/flow", timeout=5.0)
        assert flow_resp.status_code == 200
        assert 'data-dom-id="news-paywall-gate"' in flow_resp.text

        feed_resp = httpx.get(f"{base_url}/api/articles", timeout=5.0)
        assert feed_resp.status_code == 200
        articles = feed_resp.json()["articles"]
        n201 = next(a for a in articles if a["article_id"] == "n-201")
        assert n201["unlocked"] is False

        unlock_resp = httpx.post(
            f"{base_url}/api/unlock",
            json={
                "article_id": "n-201",
                "reader_email": "reader@example.invalid",
                "promo_code": "READER2026",
            },
            timeout=5.0,
        )
        assert unlock_resp.status_code == 200
        assert unlock_resp.json()["status"] == "unlocked"
        assert "battery-swap trials" in unlock_resp.json()["full_text"]

        snap = server.app.inspector.snapshot()
        assert snap["values"]["unlocked_article_id"] == "n-201"
        assert snap["values"]["unlocked_count"] == 1
        assert snap["submissions"][0]["form"] == "article_unlock"
        assert any(e["kind"] == "article_unlocked" for e in snap["events"])
    finally:
        server.stop()


def test_fault_injection_modes() -> None:
    app_500 = create_app(faults=FaultConfig(random_500_rate=1.0), seed=42)
    resp_500 = app_500.dispatch("GET", "/")
    assert resp_500.status == 500
    assert app_500.inspector.snapshot()["events"][0]["kind"] == "fault_500"

    app_dom = create_app(
        faults=FaultConfig(mutate_dom=True, cookie_banner=True), seed=3
    )
    resp_dom = app_dom.dispatch("GET", "/")
    assert resp_dom.status == 200
    assert 'data-dom-id="s3-news-masthead"' in resp_dom.body
    assert 'id="fake-cookie-banner"' in resp_dom.body


def test_seed_determinism_and_scenarios_yaml() -> None:
    app_a = create_app(seed=55)
    app_b = create_app(seed=55)
    assert (
        app_a.dispatch("GET", "/api/articles").body
        == app_b.dispatch("GET", "/api/articles").body
    )

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/news_site/scenarios.yaml"
    )
    data = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert data["site_id"] == "news_site"
    assert data["brand"] == "MekongDailySim"
    assert len(data["scenarios"]) >= 3
