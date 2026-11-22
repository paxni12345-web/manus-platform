"""Unit tests for KhaoWiki wiki_site fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites.faults import FaultConfig
from evals.fakesites.sites.wiki_site.server import create_app, create_server


def test_http_server_wiki_categories_edit_and_inspector() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        index_resp = httpx.get(f"{base_url}/", timeout=5.0)
        assert index_resp.status_code == 200
        assert "KhaoWiki" in index_resp.text
        assert 'data-dom-id="wiki-internal-links"' in index_resp.text

        flow_resp = httpx.get(f"{base_url}/flow", timeout=5.0)
        assert flow_resp.status_code == 200
        assert 'data-dom-id="wiki-edit-form"' in flow_resp.text

        cat_resp = httpx.get(
            f"{base_url}/api/articles",
            params={"category": "Geography"},
            timeout=5.0,
        )
        assert cat_resp.status_code == 200
        articles = cat_resp.json()["articles"]
        assert all(a["category"] == "Geography" for a in articles)

        edit_resp = httpx.post(
            f"{base_url}/api/edit",
            json={
                "slug": "mekong-ecology",
                "category": "Geography",
                "content": "Updated monograph on seasonal floodplains.",
            },
            timeout=5.0,
        )
        assert edit_resp.status_code == 200
        assert edit_resp.json()["status"] == "saved"

        snap = server.app.inspector.snapshot()
        assert snap["values"]["active_category"] == "Geography"
        assert snap["values"]["last_edited_slug"] == "mekong-ecology"
        assert snap["values"]["edit_count"] == 1
        assert snap["submissions"][0]["form"] == "article_edit"
        assert any(e["kind"] == "article_edited" for e in snap["events"])
    finally:
        server.stop()


def test_fault_injection_modes() -> None:
    app_500 = create_app(faults=FaultConfig(random_500_rate=1.0), seed=42)
    resp_500 = app_500.dispatch("GET", "/")
    assert resp_500.status == 500
    assert app_500.inspector.snapshot()["events"][0]["kind"] == "fault_500"

    app_dom = create_app(
        faults=FaultConfig(mutate_dom=True, cookie_banner=True), seed=5
    )
    resp_dom = app_dom.dispatch("GET", "/")
    assert resp_dom.status == 200
    assert 'data-dom-id="s5-wiki-categories"' in resp_dom.body
    assert 'id="fake-cookie-banner"' in resp_dom.body


def test_seed_determinism_and_scenarios_yaml() -> None:
    app_a = create_app(seed=77)
    app_b = create_app(seed=77)
    assert (
        app_a.dispatch("GET", "/api/articles").body
        == app_b.dispatch("GET", "/api/articles").body
    )

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/wiki_site/scenarios.yaml"
    )
    data = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert data["site_id"] == "wiki_site"
    assert data["brand"] == "KhaoWiki"
    assert len(data["scenarios"]) >= 3
