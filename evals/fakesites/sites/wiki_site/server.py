"""Deterministic KhaoWiki encyclopedia fakesite server."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from evals.fakesites.faults import FaultConfig
from evals.fakesites.framework import FakeSiteApp, FakeSiteServer, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"

_BASE_ARTICLES: list[dict[str, Any]] = [
    {
        "slug": "mekong-ecology",
        "title": "Mekong Delta Ecology",
        "category": "Geography",
        "links": ["rice-cultivation", "alluvial-soils"],
        "content": "Seasonal flood pulses sustain diverse freshwater fisheries.",
    },
    {
        "slug": "rice-cultivation",
        "title": "Rice Cultivation",
        "category": "Cuisine",
        "links": ["mekong-ecology"],
        "content": "Jasmine and glutinous varieties thrive in terraced paddies.",
    },
    {
        "slug": "alluvial-soils",
        "title": "Alluvial Soils",
        "category": "Geography",
        "links": ["mekong-ecology"],
        "content": "Nutrient-rich river sediments deposited during monsoon floods.",
    },
    {
        "slug": "deterministic-hashing",
        "title": "Deterministic Hashing",
        "category": "Computing",
        "links": [],
        "content": "Seeded hash functions enable reproducible partitioning.",
    },
]


def _build_articles(seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)  # noqa: S311
    items: list[dict[str, Any]] = []
    for entry in _BASE_ARTICLES:
        items.append(
            {
                **entry,
                "links": list(entry["links"]),
                "revision": rng.randint(1, 20),
            }
        )
    rng.shuffle(items)
    return items


def create_app(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteApp:
    """Create deterministic KhaoWiki FakeSiteApp instance."""
    cfg = (faults or FaultConfig()).model_copy(update={"seed": seed})
    app = FakeSiteApp("wiki_site", faults=cfg)
    articles = _build_articles(seed)
    edit_count = 0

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
        _path: str, query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        category = (query.get("category") or [""])[0].strip()
        slug = (query.get("slug") or [""])[0].strip()
        results = list(articles)
        if category:
            results = [
                a for a in results if str(a["category"]).lower() == category.lower()
            ]
        if slug:
            results = [a for a in results if str(a["slug"]) == slug]

        app.inspector.set_value("active_category", category or "ALL")
        app.inspector.record_event(
            "articles_listed",
            {"category": category, "slug": slug, "count": len(results)},
        )
        return SiteResponse(
            status=200,
            body=json.dumps({"brand": "KhaoWiki", "articles": results}),
            content_type="application/json",
        )

    def handle_edit(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        nonlocal edit_count
        slug = str(payload.get("slug", "")).strip()
        category = str(payload.get("category", "")).strip()
        content = str(payload.get("content", "")).strip()

        if not slug or not category or not content:
            app.inspector.record_event("edit_rejected", {"slug": slug})
            return SiteResponse(
                status=400,
                body=json.dumps({"error": "slug, category, and content required"}),
                content_type="application/json",
            )

        target = next((a for a in articles if a["slug"] == slug), None)
        if target is None:
            return SiteResponse(
                status=404,
                body=json.dumps({"error": f"Unknown slug: {slug}"}),
                content_type="application/json",
            )

        target["category"] = category
        target["content"] = content
        target["revision"] = int(target["revision"]) + 1
        edit_count += 1

        record: JsonDict = {"slug": slug, "category": category, "content": content}
        app.inspector.record_submission("article_edit", record)
        app.inspector.record_event(
            "article_edited", {"slug": slug, "revision": target["revision"]}
        )
        app.inspector.set_value("last_edited_slug", slug)
        app.inspector.set_value("edit_count", edit_count)
        return SiteResponse(
            status=200,
            body=json.dumps({"status": "saved", "article": target}),
            content_type="application/json",
        )

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("GET", "/api/articles", handle_articles)
    app.route("POST", "/api/edit", handle_edit)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create FakeSiteServer wrapping KhaoWiki app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
