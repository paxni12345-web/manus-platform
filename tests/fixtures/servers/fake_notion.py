"""In-process fake Notion API server (pages, search)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


class NotionPageIn(BaseModel):
    """Payload for creating a Notion page."""

    parent_id: str = "workspace"
    title: str
    blocks: list[str] = Field(default_factory=list)


class FakeNotionState:
    """In-memory Notion pages store."""

    def __init__(self) -> None:
        self.pages: dict[str, dict[str, Any]] = {
            "page-1": {
                "id": "page-1",
                "title": "Q1 Planning",
                "blocks": ["Agenda", "Action items"],
            }
        }


def create_fake_notion_app(
    state: FakeNotionState | None = None,
) -> tuple[FastAPI, FakeNotionState]:
    """Build a FastAPI fake Notion API server."""
    st = state or FakeNotionState()
    app = FastAPI(title="FakeNotion")

    @app.get("/v1/pages/{page_id}")
    def get_page(page_id: str) -> dict[str, Any]:
        if page_id not in st.pages:
            raise HTTPException(status_code=404, detail="object_not_found")
        return st.pages[page_id]

    @app.post("/v1/pages")
    def create_page(req: NotionPageIn) -> dict[str, Any]:
        pid = f"page-{len(st.pages) + 1}"
        page = {"id": pid, **req.model_dump()}
        st.pages[pid] = page
        return page

    @app.post("/v1/search")
    def search(query: str = "") -> dict[str, Any]:
        ql = query.lower()
        results = [p for p in st.pages.values() if not ql or ql in p["title"].lower()]
        return {"results": results}

    return app, st
