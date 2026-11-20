"""Unit tests for packages/sandbox/toolserver/routers/browser.py."""

from __future__ import annotations

from typing import Any, cast

from fastapi import FastAPI
from fastapi.testclient import TestClient

from packages.sandbox.toolserver.routers.browser import build_browser_router
from packages.sandbox.toolserver.services.browser_controller import (
    BrowserActionResult,
    BrowserController,
    BrowserControllerError,
)
from packages.sandbox.toolserver.services.screenshot_stream import (
    ScreenshotConfig,
    ScreenshotStream,
)


class _FakeDomAndShotPage:
    def __init__(self) -> None:
        self.url = "https://example.com"

    async def evaluate(self, _script: str, _max_elements: int) -> dict[str, Any]:
        return {
            "url": self.url,
            "title": "Example",
            "viewport_width": 1280,
            "viewport_height": 800,
            "truncated": False,
            "elements": [
                {
                    "tag": "button",
                    "role": "button",
                    "text": "Go",
                    "selector": "#go-btn",
                    "bbox": {"x": 5, "y": 5, "width": 50, "height": 20},
                }
            ],
        }

    async def screenshot(self, **_kwargs: Any) -> bytes:
        return b"jpeg-frame"


class _FakeController:
    def __init__(self) -> None:
        self.is_started = False
        self.console_errors = ["warn-ignored-ok"]
        self.page = _FakeDomAndShotPage()
        self.calls: list[tuple[Any, ...]] = []

    async def start(self) -> int:
        self.is_started = True
        self.calls.append(("start",))
        return 1

    def active_page(self) -> _FakeDomAndShotPage:
        return self.page

    async def navigate(self, url: str) -> BrowserActionResult:
        if url.startswith("file://"):
            raise BrowserControllerError("disallowed scheme")
        self.page.url = url
        self.calls.append(("navigate", url))
        return BrowserActionResult(True, "navigate", 1, url, "Example")

    async def click(self, selector: str | None = None) -> BrowserActionResult:
        self.calls.append(("click", selector))
        return BrowserActionResult(True, "click", 1, self.page.url, "Example")

    async def type_text(self, selector: str, text: str) -> BrowserActionResult:
        self.calls.append(("type_text", selector, text))
        return BrowserActionResult(True, "type", 1, self.page.url, "Example")

    async def scroll(self, delta_y: int = 400) -> BrowserActionResult:
        self.calls.append(("scroll", delta_y))
        return BrowserActionResult(True, "scroll", 1, self.page.url, "Example")

    async def press_key(self, key: str) -> BrowserActionResult:
        self.calls.append(("press_key", key))
        return BrowserActionResult(True, "press_key", 1, self.page.url, "Example")


def _make_client() -> tuple[TestClient, _FakeController]:
    ctrl = _FakeController()
    shots = ScreenshotStream(ScreenshotConfig(min_interval_ms=0))
    app = FastAPI()
    app.include_router(build_browser_router(cast(BrowserController, ctrl), shots))
    return TestClient(app), ctrl


def test_browser_router_executes_all_actions_and_index_lookup() -> None:
    """Every /browser HTTP route delegates cleanly through BrowserController."""
    client, ctrl = _make_client()

    nav = client.post(
        "/browser/navigate",
        json={"action": "navigate", "url": "https://acme.test"},
    )
    assert nav.status_code == 200
    assert nav.json()["url"] == "https://acme.test"
    assert nav.json()["screenshot_b64"]

    view = client.post("/browser/view")
    assert view.status_code == 200 and len(view.json()["elements"]) == 1

    assert (
        client.post("/browser/click", json={"action": "click", "index": 0}).status_code
        == 200
    )
    assert (
        client.post(
            "/browser/type",
            json={"action": "type", "selector": "#q", "text": "abc"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/browser/scroll", json={"action": "scroll", "delta_y": 250}
        ).status_code
        == 200
    )
    assert (
        client.post("/browser/key", json={"action": "key", "key": "Enter"}).status_code
        == 200
    )

    console = client.post("/browser/console")
    assert console.status_code == 200
    assert console.json() == {"console_errors": ["warn-ignored-ok"]}

    shot = client.get("/browser/screenshot")
    assert shot.status_code == 200 and shot.json()["media_type"] == "image/jpeg"

    assert ("click", "#go-btn") in ctrl.calls
    assert ("type_text", "#q", "abc") in ctrl.calls
    assert ("scroll", 250) in ctrl.calls
    assert ("press_key", "Enter") in ctrl.calls


def test_browser_router_validation_and_error_mapping() -> None:
    """Missing args, invalid indices, and controller errors return HTTP 400."""
    client, _ = _make_client()

    assert (
        client.post("/browser/navigate", json={"action": "navigate"}).status_code == 400
    )
    assert (
        client.post(
            "/browser/navigate",
            json={"action": "navigate", "url": "file:///etc/passwd"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/browser/type", json={"action": "type", "selector": "#a"}
        ).status_code
        == 400
    )
    assert (
        client.post("/browser/click", json={"action": "click", "index": 99}).status_code
        == 400
    )
    assert client.post("/browser/key", json={"action": "key"}).status_code == 400
