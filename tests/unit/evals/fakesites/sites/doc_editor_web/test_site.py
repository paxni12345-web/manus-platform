"""Unit tests for doc_editor_web fakesite (QuillForge)."""

from __future__ import annotations

import http.client
from urllib.parse import urlparse

import pytest

from evals.fakesites.faults import FaultConfig
from evals.fakesites.sites.doc_editor_web.server import create_app, create_server


def test_doc_editor_web_http_start_stop() -> None:
    server = create_server()
    base_url = server.start()
    try:
        parsed = urlparse(base_url)
        assert parsed.hostname == "127.0.0.1"
        assert parsed.port is not None
        conn = http.client.HTTPConnection("127.0.0.1", parsed.port, timeout=2.0)
        try:
            conn.request("GET", "/")
            resp = conn.getresponse()
            body = resp.read().decode("utf-8")
            assert resp.status == 200
            assert "QuillForge" in body
        finally:
            conn.close()
    finally:
        server.stop()

    with pytest.raises(RuntimeError):
        _ = server.base_url


def test_doc_editor_web_state_inspector_capture() -> None:
    app = create_app()
    get_resp = app.dispatch("GET", "/flow")
    assert get_resp.status == 200
    post_resp = app.dispatch(
        "POST",
        "/flow",
        {
            "doc_title": "Release Checklist",
            "format_mode": "markdown",
            "content": "Final approved text.",
        },
    )
    assert post_resp.status == 200
    snap = app.inspector.snapshot()
    assert snap["site_id"] == "doc_editor_web"
    assert snap["values"]["step"] == "submitted"
    assert len(snap["submissions"]) == 1
    assert snap["submissions"][0]["form"] == "save_document"
    assert any(ev["kind"] == "document_saved" for ev in snap["events"])


def test_doc_editor_web_fault_injection_and_seed_determinism() -> None:
    cfg_dom = FaultConfig(seed=77, mutate_dom=True, cookie_banner=True)
    app_a = create_app(cfg_dom)
    app_b = create_app(cfg_dom)
    res_a = app_a.dispatch("GET", "/flow")
    res_b = app_b.dispatch("GET", "/flow")
    assert res_a.status == 200
    assert res_a.body == res_b.body
    assert 'data-dom-id="s77-' in res_a.body
    assert "fake-cookie-banner" in res_a.body

    cfg_500 = FaultConfig(seed=77, random_500_rate=1.0)
    app_err = create_app(cfg_500)
    err_resp = app_err.dispatch("GET", "/")
    assert err_resp.status == 500
    assert any(
        ev["kind"] == "fault_500" for ev in app_err.inspector.snapshot()["events"]
    )
