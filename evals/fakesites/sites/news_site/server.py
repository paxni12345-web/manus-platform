"""Deterministic MekongDailySim news site fakesite server."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from evals.fakesites.faults import FaultConfig
from evals.fakesites.framework import FakeSiteApp, FakeSiteServer, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"

_BASE_STORIES: list[dict[str, Any]] = [
    {
        "article_id": "n-201",
        "headline": "Mekong Ferry Electrification Pilot Expands",
        "paywalled": True,
        "full_text": (
            "Five river ferries completed battery-swap trials this quarter, "
            "cutting diesel usage by 42 percent across commuter piers."
        ),
    },
    {
        "article_id": "n-202",
        "headline": "Night Market Solar Microgrids Lower Vendor Costs",
        "paywalled": False,
        "full_text": (
            "Shared rooftop arrays now power evening lighting for 180 stalls."
        ),
    },
    {
        "article_id": "n-203",
        "headline": "Regional Rail Freight Timetables Standardized",
        "paywalled": True,
        "full_text": (
            "Cross-border customs pre-clearance trimmed average transit by six hours."
        ),
    },
]

_MOCK_ADS: list[str] = [
    "Chaophraya Roasters — Cold Brew Delivery",
    "Isan Linen Co. — Breathable Travel Shirts",
    "Lanna Bamboo Bikes — City Commuter Frames",
]


def _build_feed(seed: int) -> tuple[list[dict[str, Any]], str]:
    rng = random.Random(seed)  # noqa: S311
    stories = [{**s, "unlocked": not bool(s["paywalled"])} for s in _BASE_STORIES]
    rng.shuffle(stories)
    ad_slot = rng.choice(_MOCK_ADS)
    return stories, ad_slot


def create_app(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteApp:
    """Create deterministic MekongDailySim FakeSiteApp instance."""
    cfg = (faults or FaultConfig()).model_copy(update={"seed": seed})
    app = FakeSiteApp("news_site", faults=cfg)
    stories, ad_slot = _build_feed(seed)
    unlocked_ids: set[str] = set()

    index_html = (_PAGES_DIR / "index.html").read_text(encoding="utf-8")
    flow_html = (_PAGES_DIR / "flow.html").read_text(encoding="utf-8")

    def handle_index(
        _path: str, _query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        app.inspector.record_event("page_view", {"page": "index"})
        return SiteResponse(status=200, body=index_html)

    def handle_flow(
        _path: str, _query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        app.inspector.record_event("page_view", {"page": "flow"})
        return SiteResponse(status=200, body=flow_html)

    def handle_articles(
        _path: str, _query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        sanitized: list[dict[str, Any]] = []
        for s in stories:
            is_open = bool(s["unlocked"]) or str(s["article_id"]) in unlocked_ids
            sanitized.append(
                {
                    "article_id": s["article_id"],
                    "headline": s["headline"],
                    "paywalled": s["paywalled"],
                    "unlocked": is_open,
                    "body": s["full_text"] if is_open else "Subscribe to unlock...",
                }
            )
        app.inspector.set_value("ads_rendered", ad_slot)
        app.inspector.record_event(
            "news_feed_loaded", {"count": len(sanitized), "ad_slot": ad_slot}
        )
        return SiteResponse(
            status=200,
            body=json.dumps(
                {"brand": "MekongDailySim", "ad_slot": ad_slot, "articles": sanitized}
            ),
            content_type="application/json",
        )

    def handle_unlock(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        article_id = str(payload.get("article_id", "")).strip()
        reader_email = str(payload.get("reader_email", "")).strip()
        promo_code = str(payload.get("promo_code", "")).strip()

        if not article_id or not reader_email:
            app.inspector.record_event("unlock_rejected", {"article_id": article_id})
            return SiteResponse(
                status=400,
                body=json.dumps({"error": "article_id and reader_email required"}),
                content_type="application/json",
            )

        target = next((s for s in stories if s["article_id"] == article_id), None)
        if target is None:
            return SiteResponse(
                status=404,
                body=json.dumps({"error": f"Unknown article_id: {article_id}"}),
                content_type="application/json",
            )

        unlocked_ids.add(article_id)
        record: JsonDict = {
            "article_id": article_id,
            "reader_email": reader_email,
            "promo_code": promo_code,
        }
        app.inspector.record_submission("article_unlock", record)
        app.inspector.record_event("article_unlocked", {"article_id": article_id})
        app.inspector.set_value("unlocked_article_id", article_id)
        app.inspector.set_value("unlocked_count", len(unlocked_ids))
        return SiteResponse(
            status=200,
            body=json.dumps(
                {
                    "status": "unlocked",
                    "article_id": article_id,
                    "full_text": target["full_text"],
                }
            ),
            content_type="application/json",
        )

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("GET", "/api/articles", handle_articles)
    app.route("POST", "/api/unlock", handle_unlock)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create FakeSiteServer wrapping MekongDailySim app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
