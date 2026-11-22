"""Unit tests for evals/fakesites/framework.py determinism and routing."""

from __future__ import annotations

import json
import urllib.request

from evals.fakesites import FakeSiteApp, FakeSiteServer, FaultConfig, SiteResponse
from packages.contracts.common import JsonDict


def _build_demo_app(seed: int = 42) -> FakeSiteApp:
    app = FakeSiteApp("demo_shop", faults=FaultConfig(seed=seed, mutate_dom=True))
    app.route(
        "GET",
        "/",
        lambda path, query, body: SiteResponse(
            status=200,
            body='<div data-dom-id="hero">Welcome</div>',
        ),
    )

    def _handle_submit(
        path: str, query: dict[str, list[str]], body: JsonDict
    ) -> SiteResponse:
        app.inspector.record_submission("order", dict(body))
        return SiteResponse(
            status=200,
            body=json.dumps({"ok": True, "item": body.get("item")}),
            content_type="application/json",
        )

    app.route("POST", "/submit", _handle_submit)
    return app


def test_deterministic_dispatch_across_identical_runs() -> None:
    app_a = _build_demo_app(seed=99)
    app_b = _build_demo_app(seed=99)

    resp_a1 = app_a.dispatch("GET", "/")
    resp_b1 = app_b.dispatch("GET", "/")
    assert resp_a1 == resp_b1
    assert 'data-dom-id="s99-hero"' in resp_a1.body

    resp_a2 = app_a.dispatch("POST", "/submit", {"item": "notebook"})
    resp_b2 = app_b.dispatch("POST", "/submit", {"item": "notebook"})
    assert resp_a2 == resp_b2
    assert app_a.inspector.snapshot() == app_b.inspector.snapshot()


def test_http_server_start_stop_and_404() -> None:
    app = _build_demo_app(seed=7)
    server = FakeSiteServer(app)
    base_url = server.start()
    try:
        with urllib.request.urlopen(f"{base_url}/") as resp:  # noqa: S310
            assert resp.status == 200
            html = resp.read().decode("utf-8")
            assert 'data-dom-id="s7-hero"' in html

        not_found = app.dispatch("GET", "/missing")
        assert not_found.status == 404
    finally:
        server.stop()
