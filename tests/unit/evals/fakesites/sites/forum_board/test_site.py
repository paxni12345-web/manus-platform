"""Unit tests for SalaForum forum_board fakesite."""

from __future__ import annotations

from pathlib import Path

import httpx
import yaml

from evals.fakesites.faults import FaultConfig
from evals.fakesites.sites.forum_board.server import create_app, create_server


def test_http_server_pagination_reply_and_inspector() -> None:
    server = create_server(seed=42)
    base_url = server.start()
    try:
        index_resp = httpx.get(f"{base_url}/", timeout=5.0)
        assert index_resp.status_code == 200
        assert "SalaForum" in index_resp.text
        assert 'data-dom-id="forum-pagination"' in index_resp.text

        flow_resp = httpx.get(f"{base_url}/flow", timeout=5.0)
        assert flow_resp.status_code == 200
        assert 'data-dom-id="reply-form"' in flow_resp.text

        page_resp = httpx.get(
            f"{base_url}/api/threads",
            params={"page": "2", "page_size": "2"},
            timeout=5.0,
        )
        assert page_resp.status_code == 200
        payload = page_resp.json()
        assert payload["page"] == 2
        assert len(payload["threads"]) == 2

        reply_resp = httpx.post(
            f"{base_url}/api/reply",
            json={
                "thread_id": "t-101",
                "author": "chaiwat",
                "body": "Book upper berth early.",
            },
            timeout=5.0,
        )
        assert reply_resp.status_code == 200
        assert reply_resp.json()["status"] == "posted"

        snap = server.app.inspector.snapshot()
        assert snap["values"]["current_page"] == 2
        assert snap["values"]["last_reply_thread"] == "t-101"
        assert snap["values"]["reply_count"] == 1
        assert snap["submissions"][0]["form"] == "post_reply"
        assert any(e["kind"] == "reply_posted" for e in snap["events"])
    finally:
        server.stop()


def test_fault_injection_modes() -> None:
    app_500 = create_app(faults=FaultConfig(random_500_rate=1.0), seed=42)
    resp_500 = app_500.dispatch("GET", "/")
    assert resp_500.status == 500
    assert app_500.inspector.snapshot()["events"][0]["kind"] == "fault_500"

    app_dom = create_app(
        faults=FaultConfig(mutate_dom=True, cookie_banner=True), seed=11
    )
    resp_dom = app_dom.dispatch("GET", "/flow")
    assert resp_dom.status == 200
    assert 'data-dom-id="s11-reply-form"' in resp_dom.body
    assert 'id="fake-cookie-banner"' in resp_dom.body


def test_seed_determinism_and_scenarios_yaml() -> None:
    app_a = create_app(seed=123)
    app_b = create_app(seed=123)
    assert (
        app_a.dispatch("GET", "/api/threads?page=1&page_size=2").body
        == app_b.dispatch("GET", "/api/threads?page=1&page_size=2").body
    )

    scenarios_path = (
        Path(__file__).resolve().parents[6]
        / "evals/fakesites/sites/forum_board/scenarios.yaml"
    )
    data = yaml.safe_load(scenarios_path.read_text(encoding="utf-8"))
    assert data["site_id"] == "forum_board"
    assert data["brand"] == "SalaForum"
    assert len(data["scenarios"]) >= 3
