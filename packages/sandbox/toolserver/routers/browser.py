"""FastAPI router for headless Chromium actions, DOM snapshots, and JPEG screenshots.

Callers: Toolserver FastAPI app assembly and browser tool endpoints.
Constraints: Uses browser_controller, dom_snapshot, and screenshot_stream only.
"""

from __future__ import annotations

import importlib
from dataclasses import asdict
from typing import Any

from packages.sandbox.toolserver.schemas import (
    BrowserActionRequest,
    BrowserActionResponse,
)
from packages.sandbox.toolserver.services.browser_controller import (
    BrowserController,
    BrowserControllerError,
)
from packages.sandbox.toolserver.services.dom_snapshot import (
    DomSnapshot,
    capture_dom_snapshot,
)
from packages.sandbox.toolserver.services.screenshot_stream import ScreenshotStream


async def _resolve_selector(
    controller: BrowserController,
    selector: str | None,
    index: int | None,
) -> str | None:
    if selector:
        return selector
    if index is None:
        return None
    snap = await capture_dom_snapshot(controller.active_page())
    for el in snap.elements:
        if el.index == index:
            return el.selector
    raise BrowserControllerError(f"DOM element index out of range: {index}")


async def _build_response(
    controller: BrowserController,
    screenshots: ScreenshotStream,
    *,
    include_dom: bool = True,
    include_screenshot: bool = False,
) -> BrowserActionResponse:
    page = controller.active_page()
    elements: list[dict[str, Any]] = []
    title = ""
    if include_dom:
        snap: DomSnapshot = await capture_dom_snapshot(page)
        title = snap.title
        elements = [asdict(el) for el in snap.elements]
    shot_b64: str | None = None
    if include_screenshot:
        frame = await screenshots.capture(page, force=True)
        shot_b64 = frame.data_b64 if frame is not None else None
    return BrowserActionResponse(
        ok=True,
        url=str(getattr(page, "url", "")),
        title=title,
        elements=elements,
        screenshot_b64=shot_b64,
        console_errors=controller.console_errors,
    )


def build_browser_router(
    controller: BrowserController, screenshots: ScreenshotStream
) -> Any:
    """Build FastAPI router exposing /browser action, DOM view, and shot endpoints."""
    fastapi = importlib.import_module("fastapi")
    http_exc = fastapi.HTTPException
    router: Any = fastapi.APIRouter(prefix="/browser", tags=["browser"])

    async def _ensure_started() -> None:
        if not controller.is_started:
            await controller.start()

    async def browser_navigate(req: BrowserActionRequest) -> BrowserActionResponse:
        if not req.url:
            raise http_exc(status_code=400, detail="url is required")
        try:
            await _ensure_started()
            await controller.navigate(req.url)
            return await _build_response(
                controller, screenshots, include_screenshot=True
            )
        except BrowserControllerError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc

    async def browser_view(include_screenshot: bool = True) -> BrowserActionResponse:
        try:
            await _ensure_started()
            return await _build_response(
                controller, screenshots, include_screenshot=include_screenshot
            )
        except BrowserControllerError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc

    async def browser_click(req: BrowserActionRequest) -> BrowserActionResponse:
        try:
            await _ensure_started()
            sel = await _resolve_selector(controller, req.selector, req.index)
            await controller.click(selector=sel)
            return await _build_response(
                controller, screenshots, include_screenshot=True
            )
        except BrowserControllerError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc

    async def browser_type(req: BrowserActionRequest) -> BrowserActionResponse:
        if req.text is None:
            raise http_exc(status_code=400, detail="text is required")
        try:
            await _ensure_started()
            sel = await _resolve_selector(controller, req.selector, req.index)
            if not sel:
                raise BrowserControllerError("selector or index is required for type")
            await controller.type_text(sel, req.text)
            return await _build_response(
                controller, screenshots, include_screenshot=True
            )
        except BrowserControllerError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc

    async def browser_scroll(req: BrowserActionRequest) -> BrowserActionResponse:
        try:
            await _ensure_started()
            await controller.scroll(delta_y=req.delta_y)
            return await _build_response(
                controller, screenshots, include_screenshot=True
            )
        except BrowserControllerError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc

    async def browser_key(req: BrowserActionRequest) -> BrowserActionResponse:
        if not req.key:
            raise http_exc(status_code=400, detail="key is required")
        try:
            await _ensure_started()
            await controller.press_key(req.key)
            return await _build_response(
                controller, screenshots, include_screenshot=True
            )
        except BrowserControllerError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc

    async def browser_console() -> dict[str, Any]:
        return {"console_errors": controller.console_errors}

    async def browser_screenshot() -> dict[str, Any]:
        try:
            await _ensure_started()
            frame = await screenshots.capture(controller.active_page(), force=True)
        except BrowserControllerError as exc:
            raise http_exc(status_code=400, detail=str(exc)) from exc
        if frame is None:
            return {"media_type": "image/jpeg", "data_b64": None}
        return {
            "seq": frame.seq,
            "media_type": frame.media_type,
            "data_b64": frame.data_b64,
            "width": frame.width,
            "height": frame.height,
        }

    routes = [
        ("/navigate", browser_navigate),
        ("/view", browser_view),
        ("/click", browser_click),
        ("/type", browser_type),
        ("/scroll", browser_scroll),
        ("/key", browser_key),
    ]
    for path, handler in routes:
        router.add_api_route(
            path, handler, methods=["POST"], response_model=BrowserActionResponse
        )
    router.add_api_route("/console", browser_console, methods=["POST"])
    router.add_api_route("/screenshot", browser_screenshot, methods=["GET"])
    return router


__all__ = ["build_browser_router"]
