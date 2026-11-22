"""Unit tests for webmail_sim fakesite (NimbusMail)."""

from __future__ import annotations

import http.client
from urllib.parse import urlparse

import pytest

from evals.fakesites.faults import FaultConfig
from evals.fakesites.sites.webmail_sim.server import create_app, create_server


def test_webmail_sim_http_start_stop() -> None:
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
            assert "NimbusMail" in body
        finally:
            conn.close()
    finally:
        server.stop()

    with pytest.raises(RuntimeError):
        _ = server.base_url


def test_webmail_sim_state_inspector_capture() -> None:
    app = create_app()
    get_resp = app.dispatch("GET", "/flow")
    assert get_resp.status == 200
    post_resp = app.dispatch(
        "POST",
        "/flow",
        {
            "recipient": "alex@nimbus.invalid",
            "subject": "Q4 Budget Review",
            "body": "Please review the attached notes.",
        },
    )
    assert post_resp.status == 200
    snap = app.inspector.snapshot()
    assert snap["site_id"] == "webmail_sim"
    assert snap["values"]["step"] == "submitted"
    assert len(snap["submissions"]) == 1
    assert snap["submissions"][0]["form"] == "compose_email"
    assert any(ev["kind"] == "email_sent" for ev in snap["events"])


def test_webmail_sim_fault_injection_and_seed_determinism() -> None:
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
