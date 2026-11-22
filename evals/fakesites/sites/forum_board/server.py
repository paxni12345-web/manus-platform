"""Deterministic SalaForum community board fakesite server."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from evals.fakesites.faults import FaultConfig
from evals.fakesites.framework import FakeSiteApp, FakeSiteServer, SiteResponse
from packages.contracts.common import JsonDict

_PAGES_DIR = Path(__file__).parent / "pages"

_BASE_THREADS: list[dict[str, Any]] = [
    {
        "thread_id": "t-101",
        "title": "Best night train routes to Chiang Mai",
        "author": "somchai",
        "replies": ["Sleeper car #9 has the quietest AC."],
    },
    {
        "thread_id": "t-102",
        "title": "Offline-first SQLite sync patterns",
        "author": "kanya",
        "replies": ["WAL mode plus monotonic Lamport clocks works well."],
    },
    {
        "thread_id": "t-103",
        "title": "Homemade mango sticky rice ratios",
        "author": "malee",
        "replies": ["Use 1:1 coconut cream to glutinous rice by volume."],
    },
    {
        "thread_id": "t-104",
        "title": "Solar micro-inverter sizing for workshops",
        "author": "anucha",
        "replies": ["Check peak afternoon shade before sizing MPPT."],
    },
]


def _build_threads(seed: int) -> list[dict[str, Any]]:
    rng = random.Random(seed)  # noqa: S311
    items: list[dict[str, Any]] = []
    for entry in _BASE_THREADS:
        items.append(
            {
                "thread_id": entry["thread_id"],
                "title": entry["title"],
                "author": entry["author"],
                "upvotes": rng.randint(5, 80),
                "replies": list(entry["replies"]),
            }
        )
    rng.shuffle(items)
    return items


def create_app(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteApp:
    """Create deterministic SalaForum FakeSiteApp instance."""
    cfg = (faults or FaultConfig()).model_copy(update={"seed": seed})
    app = FakeSiteApp("forum_board", faults=cfg)
    threads = _build_threads(seed)
    total_replies = 0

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

    def handle_threads(
        _path: str, query: dict[str, list[str]], _payload: JsonDict
    ) -> SiteResponse:
        page = max(1, int((query.get("page") or ["1"])[0]))
        page_size = max(1, int((query.get("page_size") or ["2"])[0]))
        start = (page - 1) * page_size
        sliced = threads[start : start + page_size]

        app.inspector.set_value("current_page", page)
        app.inspector.record_event(
            "threads_viewed",
            {"page": page, "page_size": page_size, "count": len(sliced)},
        )
        return SiteResponse(
            status=200,
            body=json.dumps(
                {
                    "brand": "SalaForum",
                    "page": page,
                    "page_size": page_size,
                    "total": len(threads),
                    "threads": sliced,
                }
            ),
            content_type="application/json",
        )

    def handle_reply(
        _path: str, _query: dict[str, list[str]], payload: JsonDict
    ) -> SiteResponse:
        nonlocal total_replies
        thread_id = str(payload.get("thread_id", "")).strip()
        author = str(payload.get("author", "")).strip()
        body = str(payload.get("body", "")).strip()

        if not thread_id or not author or not body:
            app.inspector.record_event("reply_rejected", {"thread_id": thread_id})
            return SiteResponse(
                status=400,
                body=json.dumps({"error": "thread_id, author, and body required"}),
                content_type="application/json",
            )

        target = next((t for t in threads if t["thread_id"] == thread_id), None)
        if target is None:
            return SiteResponse(
                status=404,
                body=json.dumps({"error": f"Unknown thread_id: {thread_id}"}),
                content_type="application/json",
            )

        target["replies"].append(f"{author}: {body}")
        total_replies += 1
        record: JsonDict = {"thread_id": thread_id, "author": author, "body": body}
        app.inspector.record_submission("post_reply", record)
        app.inspector.record_event(
            "reply_posted", {"thread_id": thread_id, "author": author}
        )
        app.inspector.set_value("last_reply_thread", thread_id)
        app.inspector.set_value("reply_count", total_replies)
        return SiteResponse(
            status=200,
            body=json.dumps(
                {
                    "status": "posted",
                    "thread_id": thread_id,
                    "replies": target["replies"],
                }
            ),
            content_type="application/json",
        )

    app.route("GET", "/", handle_index)
    app.route("GET", "/flow", handle_flow)
    app.route("GET", "/api/threads", handle_threads)
    app.route("POST", "/api/reply", handle_reply)
    return app


def create_server(
    faults: FaultConfig | None = None,
    seed: int = 42,
) -> FakeSiteServer:
    """Create FakeSiteServer wrapping SalaForum app."""
    return FakeSiteServer(create_app(faults=faults, seed=seed))


__all__ = ["create_app", "create_server"]
