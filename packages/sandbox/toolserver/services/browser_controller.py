"""Playwright browser lifecycle, single-context tab manager, and action executor.

Used by toolserver browser endpoints and DOM/screenshot services to isolate one
Playwright BrowserContext per sandbox while blocking downloads and unwanted popups.
"""

from __future__ import annotations

import contextlib
import importlib
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from packages.contracts.sandbox import ResourceLimits

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_DEFAULT_TIMEOUT_MS = min(ResourceLimits().cmd_timeout_s, 30) * 1000


class BrowserControllerError(RuntimeError):
    """Raised when Playwright operations fail or an action is invalid."""


@dataclass(frozen=True, slots=True)
class BrowserConfig:
    """Configuration for a sandbox-scoped Playwright browser context."""

    headless: bool = True
    user_agent: str = DEFAULT_USER_AGENT
    viewport: tuple[int, int] = (1280, 800)
    max_tabs: int = 8
    action_timeout_ms: int = _DEFAULT_TIMEOUT_MS


@dataclass(frozen=True, slots=True)
class BrowserPageInfo:
    """Public metadata for an open browser tab."""

    tab_id: int
    url: str
    title: str
    active: bool


@dataclass(frozen=True, slots=True)
class BrowserActionResult:
    """Normalized outcome returned by browser control operations."""

    ok: bool
    action: str
    tab_id: int
    url: str
    title: str = ""
    value: Any = None


ActionResult = BrowserActionResult


class BrowserController:
    """Manages one Playwright browser context and its tabs for a sandbox."""

    def __init__(self, config: BrowserConfig | None = None) -> None:
        self._cfg = config or BrowserConfig()
        self._pw: Any = None
        self._browser: Any = None
        self._context: Any = None
        self._tabs: dict[int, Any] = {}
        self._active_tab_id: int | None = None
        self._next_tab_id = 1
        self._console_errors: list[str] = []

    @property
    def is_started(self) -> bool:
        return self._context is not None

    @property
    def console_errors(self) -> list[str]:
        return list(self._console_errors)

    async def start(self) -> int:
        """Launch Chromium and create one download-free BrowserContext."""
        if self._context is not None and self._active_tab_id is not None:
            return self._active_tab_id
        try:
            pw_mod = importlib.import_module("playwright.async_api")
        except ImportError as exc:
            raise BrowserControllerError("playwright is not installed") from exc
        cfg = self._cfg
        self._pw = await pw_mod.async_playwright().start()
        args = ["--no-sandbox", "--disable-dev-shm-usage"]
        self._browser = await self._pw.chromium.launch(headless=cfg.headless, args=args)
        vp = {"width": cfg.viewport[0], "height": cfg.viewport[1]}
        self._context = await self._browser.new_context(
            user_agent=cfg.user_agent, viewport=vp, accept_downloads=False
        )
        self._context.set_default_timeout(cfg.action_timeout_ms)
        self._context.on("page", self._on_new_page)
        return self._track(await self._context.new_page(), make_active=True)

    def _on_new_page(self, page: Any) -> None:
        page.on("download", lambda dl: dl.cancel())
        if len(self._tabs) >= self._cfg.max_tabs:
            with contextlib.suppress(Exception):
                _ = page.close()
        elif all(p is not page for p in self._tabs.values()):
            self._track(page, make_active=False)

    def _track(self, page: Any, *, make_active: bool) -> int:
        tid = self._next_tab_id
        self._next_tab_id += 1
        self._tabs[tid] = page
        if make_active or self._active_tab_id is None:
            self._active_tab_id = tid
        page.on("console", lambda m: self._push_err(m, console=True))
        page.on("pageerror", lambda err: self._push_err(err, console=False))
        return tid

    def _push_err(self, msg: Any, *, console: bool) -> None:
        if console and getattr(msg, "type", "") != "error":
            return
        self._console_errors.append(str(getattr(msg, "text", msg)))
        del self._console_errors[:-200]

    def active_page(self, tab_id: int | None = None) -> Any:
        """Return the active (or switched-to) Playwright Page, raising if stopped."""
        if tab_id is not None:
            if tab_id not in self._tabs:
                raise BrowserControllerError(f"unknown tab_id: {tab_id}")
            self._active_tab_id = tab_id
        if self._active_tab_id is None or self._active_tab_id not in self._tabs:
            raise BrowserControllerError("browser not started or no active tab")
        return self._tabs[self._active_tab_id]

    async def new_tab(self, url: str | None = None) -> int:
        """Open a tab inside the single context, enforcing max_tabs."""
        if self._context is None:
            await self.start()
        if len(self._tabs) >= self._cfg.max_tabs:
            raise BrowserControllerError(f"max_tabs={self._cfg.max_tabs} exceeded")
        tid = self._track(await self._context.new_page(), make_active=True)
        return (await self.navigate(url, tid)).tab_id if url else tid

    def switch_tab(self, tab_id: int) -> int:
        self.active_page(tab_id)
        return tab_id

    async def close_tab(self, tab_id: int) -> None:
        page = self._tabs.pop(tab_id, None)
        if page is None:
            raise BrowserControllerError(f"unknown tab_id: {tab_id}")
        with contextlib.suppress(Exception):
            await page.close()
        if self._active_tab_id == tab_id:
            self._active_tab_id = next(iter(self._tabs), None)

    async def list_tabs(self) -> list[BrowserPageInfo]:
        """List metadata for all tracked tabs."""
        res: list[BrowserPageInfo] = []
        for tid, p in self._tabs.items():
            u, active = str(getattr(p, "url", "")), tid == self._active_tab_id
            res.append(BrowserPageInfo(tid, u, await _title(p), active))
        return res

    async def navigate(self, url: str, tab_id: int | None = None) -> ActionResult:
        """Navigate a tab to an allowed HTTP/HTTPS/about URL."""
        scheme = urlparse(url).scheme.lower()
        if scheme not in {"http", "https", "about"}:
            raise BrowserControllerError(f"disallowed URL scheme: {scheme!r}")
        await self.active_page(tab_id).goto(url, wait_until="domcontentloaded")
        return await self._done("navigate")

    async def click(
        self,
        selector: str | None = None,
        x: float | None = None,
        y: float | None = None,
        tab_id: int | None = None,
    ) -> ActionResult:
        """Click an element by CSS selector or viewport coordinates."""
        page = self.active_page(tab_id)
        if selector:
            await page.locator(selector).first.click()
        elif x is not None and y is not None:
            await page.mouse.click(x, y)
        else:
            raise BrowserControllerError("click requires selector or (x, y)")
        return await self._done("click")

    async def type_text(
        self,
        selector: str,
        text: str,
        clear: bool = True,
        submit: bool = False,
        tab_id: int | None = None,
    ) -> ActionResult:
        """Fill or type text into selector and optionally press Enter."""
        loc = self.active_page(tab_id).locator(selector).first
        await (loc.fill(text) if clear else loc.type(text))
        if submit:
            await loc.press("Enter")
        return await self._done("type")

    async def scroll(
        self, delta_x: int = 0, delta_y: int = 400, tab_id: int | None = None
    ) -> ActionResult:
        """Scroll viewport via mouse wheel."""
        await self.active_page(tab_id).mouse.wheel(delta_x, delta_y)
        return await self._done("scroll")

    async def press_key(self, key: str, tab_id: int | None = None) -> ActionResult:
        """Dispatch a keyboard key press."""
        await self.active_page(tab_id).keyboard.press(key)
        return await self._done("press_key")

    async def evaluate(self, script: str, tab_id: int | None = None) -> ActionResult:
        """Evaluate JavaScript in page context."""
        val = await self.active_page(tab_id).evaluate(script)
        return await self._done("evaluate", val)

    async def select_option(
        self,
        selector: str,
        *,
        value: str | None = None,
        label: str | None = None,
        tab_id: int | None = None,
    ) -> ActionResult:
        """Select an `<option>` by value or label in a `<select>` element."""
        kw = {"value": value} if value is not None else {"label": label}
        chosen = (
            await self.active_page(tab_id).locator(selector).first.select_option(**kw)
        )
        return await self._done("select_option", chosen)

    async def hover(self, selector: str, tab_id: int | None = None) -> ActionResult:
        """Hover the mouse cursor over an element."""
        await self.active_page(tab_id).locator(selector).first.hover()
        return await self._done("hover")

    async def drag(
        self, from_selector: str, to_selector: str, tab_id: int | None = None
    ) -> ActionResult:
        """Drag from `from_selector` and drop onto `to_selector`."""
        page = self.active_page(tab_id)
        await page.locator(from_selector).first.drag_to(page.locator(to_selector).first)
        return await self._done("drag")

    async def screenshot_full(
        self, save_path: str, selector: str | None = None, tab_id: int | None = None
    ) -> ActionResult:
        """Capture a full-page or element screenshot to `save_path`."""
        page = self.active_page(tab_id)
        if selector:
            await page.locator(selector).first.screenshot(path=save_path)
        else:
            await page.screenshot(path=save_path, full_page=True)
        return await self._done("screenshot_full", save_path)

    async def close(self) -> None:
        """Close all browser resources cleanly."""
        self._tabs.clear()
        self._active_tab_id = None
        for attr, m in (("_context", "close"), ("_browser", "close"), ("_pw", "stop")):
            if (obj := getattr(self, attr)) is not None:
                with contextlib.suppress(Exception):
                    await getattr(obj, m)()
                setattr(self, attr, None)

    async def _done(self, action: str, value: Any = None) -> ActionResult:
        page = self.active_page()
        u, t = str(getattr(page, "url", "")), await _title(page)
        return ActionResult(True, action, self._active_tab_id or 0, u, t, value)


async def _title(page: Any) -> str:
    with contextlib.suppress(Exception):
        return str(await page.title())
    return ""
