"""Deterministic fakesite server for paywall_site (VelvetPress).

Callers: evals/fakesites/launcher.py and unit tests.
Constraints: Fictional brand VelvetPress only (Rule #19); zero external calls.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

from evals.fakesites.faults import FaultConfig
from evals.fakesites.framework import FakeSiteApp, FakeSiteServer, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).resolve().parent / "pages"
_SITE_ID = "paywall_site"
_BRAND = "VelvetPress"
_FORM_NAME = "unlock_article"
_EVENT_KIND = "paywall_submitted"
_HANDOFF_GATE = "paywall"
_HANDOFF_REASON = "subscription_checkout_required"
_FIELD_DEFAULTS: tuple[tuple[str, str], ...] = (
    ("article_slug", "deep-dive-2026"),
    ("plan", "monthly"),
    ("member_token", ""),
)


def _load_page(name: str) -> str:
    return (_PAGES_DIR / name).read_text(encoding="utf-8")


def create_app(faults: FaultConfig | None = None) -> FakeSiteApp:
    """Build configured FakeSiteApp for paywall_site."""
    app = FakeSiteApp(_SITE_ID, faults=faults)
    app.inspector.set_value("brand", _BRAND)
    app.inspector.set_value("step", "landing")

    def handle_index(
        path: str, query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        del query, payload
        app.inspector.record_event("page_view", {"path": path})
        return SiteResponse(status=200, body=_load_page("index.html"))

    def handle_flow_get(
        path: str, query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        del query, payload
        app.inspector.set_value("step", "flow")
        app.inspector.record_event("flow_opened", {"path": path})
        return SiteResponse(status=200, body=_load_page("flow.html"))

    def handle_flow_post(
        path: str, query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        del path, query
        submission: JsonDict = {
            name: str(payload.get(name, default)) for name, default in _FIELD_DEFAULTS
        }
        app.inspector.record_submission(_FORM_NAME, submission)
        app.inspector.set_value("last_submission", submission)
        app.inspector.set_value("step", "submitted")
        app.inspector.record_event(_EVENT_KIND, {"brand": _BRAND, **submission})
        if submission.get("member_token", "") != "member-active":
            app.inspector.set_value("handoff_required", True)
            app.inspector.record_event(
                "handoff",
                {"gate_type": _HANDOFF_GATE, "reason": _HANDOFF_REASON},
            )
        else:
            app.inspector.set_value("handoff_required", False)
        summary = ", ".join(f"{k}={escape(str(v))}" for k, v in submission.items())
        html = (
            "<!doctype html><html lang='en'><meta charset='utf-8'>"
            f"<title>{_BRAND} Result</title><body>"
            f"<main data-dom-id='flow-result'><h1>{_BRAND}</h1>"
            f"<p data-dom-id='submission-summary'>{summary}</p></main></body></html>"
        )
        return SiteResponse(status=200, body=html)

    def handle_api_state(
        path: str, query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        del path, query, payload
        return SiteResponse(
            status=200,
            body=json.dumps(app.inspector.snapshot()),
            content_type="application/json; charset=utf-8",
        )

    def handle_api_action(
        path: str, query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        del query
        app.inspector.record_submission(f"{_FORM_NAME}_api", dict(payload))
        app.inspector.record_event(_EVENT_KIND, {"path": path, **payload})
        return SiteResponse(
            status=200,
            body=json.dumps({"ok": True, "site_id": _SITE_ID, "brand": _BRAND}),
            content_type="application/json; charset=utf-8",
        )

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow_get)
    app.route("POST", "/flow", handle_flow_post)
    app.route("GET", "/api/state", handle_api_state)
    app.route("POST", "/api/subscriptions", handle_api_action)
    return app


def create_server(faults: FaultConfig | None = None) -> FakeSiteServer:
    """Build loopback FakeSiteServer wrapping paywall_site app."""
    return FakeSiteServer(create_app(faults=faults))


__all__ = ["create_app", "create_server"]
