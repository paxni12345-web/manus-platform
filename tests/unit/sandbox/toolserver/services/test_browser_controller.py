"""Unit tests for packages/sandbox/toolserver/services/browser_controller.py."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest

from packages.sandbox.toolserver.services.browser_controller import (
    BrowserConfig,
    BrowserController,
    BrowserControllerError,
)


class _FakeLocator:
    def __init__(self, page: _FakePage, selector: str) -> None:
        self._page = page
        self._selector = selector
        self.first = self

    async def click(self) -> None:
        self._page.actions.append(("click_selector", self._selector))

    async def fill(self, text: str) -> None:
        self._page.actions.append(("fill", self._selector, text))

    async def type(self, text: str) -> None:
        self._page.actions.append(("type", self._selector, text))

    async def press(self, key: str) -> None:
        self._page.actions.append(("locator_press", self._selector, key))


class _FakeMouse:
    def __init__(self, page: _FakePage) -> None:
        self._page = page

    async def click(self, x: float, y: float) -> None:
        self._page.actions.append(("mouse_click", x, y))

    async def wheel(self, dx: int, dy: int) -> None:
        self._page.actions.append(("wheel", dx, dy))


class _FakeKeyboard:
    def __init__(self, page: _FakePage) -> None:
        self._page = page

    async def press(self, key: str) -> None:
        self._page.actions.append(("key", key))


class _FakePage:
    def __init__(self, url: str = "about:blank", title: str = "Blank") -> None:
        self.url = url
        self._title = title
        self.actions: list[tuple[Any, ...]] = []
        self.listeners: dict[str, list[Callable[[Any], Any]]] = {}
        self.closed = False
        self.mouse = _FakeMouse(self)
        self.keyboard = _FakeKeyboard(self)

    def on(self, event: str, cb: Callable[[Any], Any]) -> None:
        self.listeners.setdefault(event, []).append(cb)

    def emit(self, event: str, payload: Any) -> None:
        for cb in self.listeners.get(event, []):
            cb(payload)

    async def title(self) -> str:
        return self._title

    async def goto(self, url: str, wait_until: str = "domcontentloaded") -> None:
        self.url = url
        self._title = f"Title:{url}"
        self.actions.append(("goto", url, wait_until))

    def locator(self, selector: str) -> _FakeLocator:
        return _FakeLocator(self, selector)

    async def evaluate(self, script: str) -> Any:
        self.actions.append(("evaluate", script))
        return {"ok": True}

    async def close(self) -> None:
        self.closed = True


class _FakeContext:
    def __init__(self) -> None:
        self.pages: list[_FakePage] = []
        self.default_timeout: int | None = None
        self.on_page_cb: Callable[[_FakePage], Any] | None = None
        self.closed = False

    def set_default_timeout(self, ms: int) -> None:
        self.default_timeout = ms

    def on(self, event: str, cb: Callable[[Any], Any]) -> None:
        if event == "page":
            self.on_page_cb = cb

    async def new_page(self) -> _FakePage:
        page = _FakePage()
        self.pages.append(page)
        return page

    async def close(self) -> None:
        self.closed = True


class _FakePlaywrightHarness:
    def __init__(self) -> None:
        self.context = _FakeContext()
        self.launch_kwargs: dict[str, Any] = {}
        self.ctx_kwargs: dict[str, Any] = {}
        self.stopped = False

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        harness = self

        class _Browser:
            async def new_context(self, **kwargs: Any) -> _FakeContext:
                harness.ctx_kwargs = kwargs
                return harness.context

            async def close(self) -> None:
                return None

        class _Chromium:
            async def launch(self, **kwargs: Any) -> _Browser:
                harness.launch_kwargs = kwargs
                return _Browser()

        class _PW:
            chromium = _Chromium()

            async def stop(self) -> None:
                harness.stopped = True

        class _Starter:
            async def start(self) -> _PW:
                return _PW()

        fake_mod = SimpleNamespace(async_playwright=lambda: _Starter())
        monkeypatch.setitem(sys.modules, "playwright.async_api", fake_mod)


def test_browser_controller_all_actions_and_scheme_guard(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mock page tests every action, scheme allowlist, console capture, and close."""
    harness = _FakePlaywrightHarness()
    harness.install(monkeypatch)
    ctrl = BrowserController(BrowserConfig(headless=True, max_tabs=3))

    async def _run() -> None:
        t1 = await ctrl.start()
        assert t1 == 1 and ctrl.is_started
        assert harness.ctx_kwargs["accept_downloads"] is False

        nav = await ctrl.navigate("https://example.com")
        assert nav.ok and nav.url == "https://example.com"

        with pytest.raises(BrowserControllerError):
            await ctrl.navigate("file:///etc/passwd")
        with pytest.raises(BrowserControllerError):
            await ctrl.navigate("javascript:alert(1)")

        await ctrl.click(selector="#submit")
        await ctrl.click(x=10.0, y=20.0)
        with pytest.raises(BrowserControllerError):
            await ctrl.click()

        await ctrl.type_text("#q", "hello", clear=True, submit=True)
        await ctrl.type_text("#q2", "world", clear=False)
        await ctrl.scroll(delta_y=300)
        await ctrl.press_key("Tab")
        ev = await ctrl.evaluate("1 + 1")
        assert ev.value == {"ok": True}

        page = ctrl.active_page()
        page.emit("console", SimpleNamespace(type="info", text="ignored"))
        page.emit("console", SimpleNamespace(type="error", text="ReferenceError"))
        page.emit("pageerror", RuntimeError("Unhandled"))
        assert ctrl.console_errors == ["ReferenceError", "Unhandled"]

        await ctrl.close()
        assert harness.stopped
        assert not bool(ctrl.is_started)

    asyncio.run(_run())


def test_browser_controller_tab_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Single-context tab management enforces max_tabs and switches safely."""
    harness = _FakePlaywrightHarness()
    harness.install(monkeypatch)
    ctrl = BrowserController(BrowserConfig(max_tabs=2))

    async def _run() -> None:
        t1 = await ctrl.start()
        t2 = await ctrl.new_tab("https://example.org")
        tabs = await ctrl.list_tabs()
        assert len(tabs) == 2 and t2 == 2
        with pytest.raises(BrowserControllerError):
            await ctrl.new_tab()
        assert ctrl.switch_tab(t1) == t1
        await ctrl.close_tab(t2)
        assert len(await ctrl.list_tabs()) == 1
        await ctrl.close()

    asyncio.run(_run())
