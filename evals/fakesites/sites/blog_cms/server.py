"""Deterministic SukhothaiPress blog CMS fakesite server."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from evals.fakesites.faults import FaultConfig
from evals.fakesites.framework import FakeSiteApp, FakeSiteServer, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"

_BASE_POSTS: list[dict[str, Any]] = [
    {
        "post_id": "p-301",
        "title": "Designing Resilient Offline Queues",
        "status": "draft",
        "tags": ["architecture"],
        "body": "Initial draft covering idempotent retry queues.",
    },
    {
        "post_id": "p-302",
        "title": "Monsoon Fieldnotes from Northern Orchards",
        "status": "draft",
        "tags": ["fieldnotes"],
        "body": "Notes on drainage terraces and soil moisture sensors.",
    },
    {
        "post_id": "p-303",
        "title": "SukhothaiPress v1.4 Release Summary",
        "status": "published",
        "tags": ["release"],
        "body": "Summary of markdown preview improvements.",
    },
]


def _build_posts(seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)  # noqa: S311
    items: list[dict[str, Any]] = []
    for entry in _BASE_POSTS:
        items.append(
            {
                **entry,
                "tags": list(entry["tags"]),
                "word_goal": rng.randint(400, 1200),
            }
        )
    rng.shuffle(items)
    return items


def _normalize_tags(raw_tags: Any) -> list[str]:
    if isinstance(raw_tags, list):
        return [str(t).strip().lower() for t in raw_tags if str(t).strip()]
    return [t.strip().lower() for t in str(raw_tags or "").split(",") if t.strip()]


def create_app(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteApp:
    """Create deterministic SukhothaiPress FakeSiteApp instance."""
    cfg = (faults or FaultConfig()).model_copy(update={"seed": seed})
    app = FakeSiteApp("blog_cms", faults=cfg)
    posts = _build_posts(seed)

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

    def handle_posts(
        _path: str, query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        status_filter = (query.get("status") or [""])[0].strip().lower()
        results = list(posts)
        if status_filter:
            results = [p for p in results if str(p["status"]).lower() == status_filter]

        draft_count = sum(1 for p in posts if p["status"] == "draft")
        app.inspector.set_value("draft_count", draft_count)
        app.inspector.record_event(
            "posts_listed", {"status": status_filter, "count": len(results)}
        )
        return SiteResponse(
            status=200,
            body=json.dumps({"brand": "SukhothaiPress", "posts": results}),
            content_type="application/json",
        )

    def handle_publish(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        post_id = str(payload.get("post_id", "")).strip()
        title = str(payload.get("title", "")).strip()
        tags = _normalize_tags(payload.get("tags", ""))
        body = str(payload.get("body", "")).strip()

        if not post_id or not title or not tags:
            app.inspector.record_event("publish_rejected", {"post_id": post_id})
            return SiteResponse(
                status=400,
                body=json.dumps({"error": "post_id, title, and tags required"}),
                content_type="application/json",
            )

        target = next((p for p in posts if p["post_id"] == post_id), None)
        if target is None:
            return SiteResponse(
                status=404,
                body=json.dumps({"error": f"Unknown post_id: {post_id}"}),
                content_type="application/json",
            )

        target["title"] = title
        target["tags"] = tags
        if body:
            target["body"] = body
        target["status"] = "published"

        published_count = sum(1 for p in posts if p["status"] == "published")
        record: JsonDict = {
            "post_id": post_id,
            "title": title,
            "tags": tags,
        }
        app.inspector.record_submission("publish_post", record)
        app.inspector.record_event("post_published", {"post_id": post_id, "tags": tags})
        app.inspector.set_value("last_published_id", post_id)
        app.inspector.set_value("published_count", published_count)
        return SiteResponse(
            status=200,
            body=json.dumps({"status": "published", "post": target}),
            content_type="application/json",
        )

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("GET", "/api/posts", handle_posts)
    app.route("POST", "/api/publish", handle_publish)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create FakeSiteServer wrapping SukhothaiPress app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
