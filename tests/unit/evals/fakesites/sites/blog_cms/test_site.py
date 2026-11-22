"""Unit tests for SukhothaiPress blog_cms fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites.faults import FaultConfig
from evals.fakesites.sites.blog_cms.server import create_app, create_server


def test_http_server_draft_edit_publish_and_inspector() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        index_resp = httpx.get(f"{base_url}/", timeout=5.0)
        assert index_resp.status_code == 200
        assert "SukhothaiPress" in index_resp.text
        assert 'data-dom-id="cms-tags-panel"' in index_resp.text

        flow_resp = httpx.get(f"{base_url}/flow", timeout=5.0)
        assert flow_resp.status_code == 200
        assert 'data-dom-id="cms-editor-form"' in flow_resp.text

        drafts_resp = httpx.get(
            f"{base_url}/api/posts",
            params={"status": "draft"},
            timeout=5.0,
        )
        assert drafts_resp.status_code == 200
        assert len(drafts_resp.json()["posts"]) == 2

        pub_resp = httpx.post(
            f"{base_url}/api/publish",
            json={
                "post_id": "p-301",
                "title": "Designing Resilient Offline Queues (v2)",
                "tags": ["architecture", "release"],
                "body": "Finalized operational checklist.",
            },
            timeout=5.0,
        )
        assert pub_resp.status_code == 200
        assert pub_resp.json()["status"] == "published"

        snap = server.app.inspector.snapshot()
        assert snap["values"]["draft_count"] == 2
        assert snap["values"]["last_published_id"] == "p-301"
        assert snap["values"]["published_count"] == 2
        assert snap["submissions"][0]["form"] == "publish_post"
        assert any(e["kind"] == "post_published" for e in snap["events"])
    finally:
        server.stop()


def test_fault_injection_modes() -> None:
    app_500 = create_app(faults=FaultConfig(random_500_rate=1.0), seed=42)
    resp_500 = app_500.dispatch("GET", "/")
    assert resp_500.status == 500
    assert app_500.inspector.snapshot()["events"][0]["kind"] == "fault_500"

    app_dom = create_app(
        faults=FaultConfig(mutate_dom=True, cookie_banner=True), seed=9
    )
    resp_dom = app_dom.dispatch("GET", "/flow")
    assert resp_dom.status == 200
    assert 'data-dom-id="s9-cms-editor-form"' in resp_dom.body
    assert 'id="fake-cookie-banner"' in resp_dom.body


def test_seed_determinism_and_scenarios_yaml() -> None:
    app_a = create_app(seed=2026)
    app_b = create_app(seed=2026)
    assert (
        app_a.dispatch("GET", "/api/posts").body
        == app_b.dispatch("GET", "/api/posts").body
    )

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/blog_cms/scenarios.yaml"
    )
    data = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert data["site_id"] == "blog_cms"
    assert data["brand"] == "SukhothaiPress"
    assert len(data["scenarios"]) >= 3
