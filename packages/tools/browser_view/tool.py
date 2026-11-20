"""Browser view tool for capturing interactive DOM elements and viewport screenshots.

Callers: Agent tool runner and built-in tool catalog (`packages/tools/catalog.py`).
Constraints: Read-only observation; emits `browser_frame` and wraps DOM as untrusted.
"""

from __future__ import annotations

from typing import Any, cast

from packages.contracts.events.base import EventType
from packages.contracts.events.tools import BrowserFrame
from packages.contracts.tool import ToolResult, ToolSpec
from packages.security.untrusted_wrapper import escape_untrusted_tags, wrap_untrusted
from packages.tools.base import Tool, ToolContext
from packages.tools.sandbox_binding import SandboxBinding

from .schema import TOOL_SPEC, BrowserViewArgs


def _normalize_elements(
    raw_elements: Any,
    *,
    max_elements: int,
) -> list[dict[str, Any]]:
    if not isinstance(raw_elements, list):
        return []
    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_elements[:max_elements]):
        if not isinstance(item, dict):
            continue
        tag = str(item.get("tag") or "div").lower()
        text = escape_untrusted_tags(str(item.get("text") or "").strip())
        entry: dict[str, Any] = {
            "index": idx,
            "tag": tag,
            "text": text,
            "selector": str(item.get("selector") or f"[data-manus-idx='{idx}']"),
        }
        for key in ("type", "role", "name", "placeholder", "href", "value"):
            if item.get(key) is not None:
                entry[key] = escape_untrusted_tags(str(item[key]))
        if "contenteditable" in item:
            entry["contenteditable"] = bool(item["contenteditable"])
        normalized.append(entry)
    return normalized


class BrowserViewTool(Tool):
    """Capture indexed interactive DOM elements and an optional viewport screenshot."""

    args_model = BrowserViewArgs
    args_schema = BrowserViewArgs

    def spec(self) -> ToolSpec:
        return TOOL_SPEC

    async def run(
        self,
        args: BrowserViewArgs | dict[str, Any],
        ctx: ToolContext,
    ) -> ToolResult:
        parsed = (
            args
            if isinstance(args, BrowserViewArgs)
            else cast(BrowserViewArgs, self.validate_args(args))
        )

        sandbox = SandboxBinding.from_context(ctx)
        raw = await sandbox.browser(
            "view",
            {
                "action": "snapshot",
                "include_screenshot": parsed.include_screenshot,
                "max_elements": parsed.max_elements,
            },
        )

        url = str(raw.get("url") or "about:blank")
        title = str(raw.get("title") or "")
        safe_title = escape_untrusted_tags(title)
        elements = _normalize_elements(
            raw.get("elements"),
            max_elements=parsed.max_elements,
        )

        ctx.extra["browser_snapshot"] = {
            "url": url,
            "title": title,
            "elements": elements,
            "stale": False,
        }

        shot = raw.get("screenshot_b64") if parsed.include_screenshot else None
        shot_str = shot if isinstance(shot, str) and shot else None
        if shot_str is not None and ctx.event_emitter is not None:
            prefixes = ("data:", "http://", "https://", "s3://", "file://")
            image_ref = (
                shot_str
                if shot_str.startswith(prefixes)
                else f"data:image/jpeg;base64,{shot_str}"
            )
            frame = BrowserFrame(image_ref=image_ref, url=url, title=title)
            await ctx.event_emitter.emit(
                ctx.resolved_task_id,
                EventType.browser_frame,
                frame.model_dump(mode="json"),
            )

        if elements:
            lines = [
                f"[{el['index']}] <{el['tag']}> {el['text']}".rstrip()
                for el in elements
            ]
            body = "\n".join(lines)
        else:
            body = "No interactive elements found."

        summary = (
            f"Title: {safe_title}\nURL: {url}\nElements ({len(elements)}):\n{body}"
        )
        wrapped = wrap_untrusted(summary, source=url)

        return ToolResult(
            ok=True,
            output={
                "url": url,
                "title": safe_title,
                "elements": elements,
                "element_count": len(elements),
                "screenshot_b64": shot_str,
                "content": wrapped,
            },
        )


TOOL = BrowserViewTool()


def build_tool() -> BrowserViewTool:
    """Construct the default BrowserViewTool instance."""
    return BrowserViewTool()


__all__ = ["TOOL", "BrowserViewTool", "build_tool"]
