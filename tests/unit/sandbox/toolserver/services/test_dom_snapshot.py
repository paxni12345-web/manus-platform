"""Unit tests for packages/sandbox/toolserver/services/dom_snapshot.py."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from packages.sandbox.toolserver.services.dom_snapshot import (
    SNAPSHOT_EXTRACTION_JS,
    capture_dom_snapshot,
    format_snapshot_for_llm,
    parse_raw_elements,
)


class _FakeSnapshotPage:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload
        self.last_arg: int | None = None

    async def evaluate(self, script: str, max_elements: int) -> dict[str, Any]:
        assert "getComputedStyle" in script
        assert 'style.display === "none"' in script
        self.last_arg = max_elements
        return self._payload


def test_parse_raw_elements_indexing_and_limit() -> None:
    """Extracted DOM elements get stable 0..N-1 indices capped by max_elements."""
    raw = [
        {
            "index": 99,
            "tag": "BUTTON",
            "role": "button",
            "text": "  Sign in  ",
            "selector": "#login",
            "bbox": {"x": 10, "y": 20, "width": 80, "height": 30},
        },
        {
            "index": 105,
            "tag": "input",
            "role": "textbox",
            "text": "Email",
            "selector": "input[name='email']",
            "input_type": "email",
            "bbox": {"x": 10, "y": 60, "width": 160, "height": 28},
        },
        {
            "index": 200,
            "tag": "a",
            "role": "link",
            "text": "Forgot",
            "selector": "a[href='/reset']",
            "href": "/reset",
            "bbox": {"x": 10, "y": 95, "width": 50, "height": 18},
        },
    ]

    elements, truncated = parse_raw_elements(raw, max_elements=2)
    assert truncated is True
    assert [el.index for el in elements] == [0, 1]
    assert elements[0].text == "Sign in"
    assert elements[1].input_type == "email"

    with pytest.raises(ValueError):
        parse_raw_elements(raw, max_elements=0)


def test_capture_dom_snapshot_hides_invisible_and_formats_for_llm() -> None:
    """Snapshot script excludes hidden elements and formats deterministic output."""
    assert 'visibility === "hidden"' in SNAPSHOT_EXTRACTION_JS
    assert 'display === "none"' in SNAPSHOT_EXTRACTION_JS

    page = _FakeSnapshotPage(
        {
            "url": "https://example.com/app",
            "title": "Demo App",
            "viewport_width": 1280,
            "viewport_height": 800,
            "truncated": False,
            "elements": [
                {
                    "tag": "button",
                    "role": "button",
                    "text": "Submit",
                    "selector": "#submit-btn",
                    "bbox": {"x": 100.0, "y": 200.0, "width": 90.0, "height": 32.0},
                },
                {
                    "tag": "a",
                    "role": "link",
                    "text": "Docs",
                    "selector": "a[data-testid='docs']",
                    "href": "/docs",
                    "bbox": {"x": 20.0, "y": 15.0, "width": 40.0, "height": 18.0},
                },
            ],
        }
    )

    snapshot = asyncio.run(capture_dom_snapshot(page, max_elements=10))
    assert page.last_arg == 10
    assert snapshot.url == "https://example.com/app"
    assert [el.index for el in snapshot.elements] == [0, 1]

    rendered = format_snapshot_for_llm(snapshot)
    assert "URL: https://example.com/app" in rendered
    assert "[0] <button role=button> 'Submit' @(100,200)" in rendered
    assert "[1] <a role=link> 'Docs' @(20,15) (href=/docs)" in rendered
