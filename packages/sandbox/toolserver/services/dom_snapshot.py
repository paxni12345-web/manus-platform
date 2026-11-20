"""DOM interactive element extraction and bounded snapshot serialization.

Extracts visible interactive elements (a, button, input, select, textarea, [role])
with normalized indices, text labels, selectors, and bounding boxes for LLM agents.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from packages.contracts.sandbox import ResourceLimits

DEFAULT_MAX_ELEMENTS = 80
DEFAULT_DOM_TIMEOUT_MS = min(ResourceLimits().cmd_timeout_s, 30) * 1000

SNAPSHOT_EXTRACTION_JS = """(maxElements) => {
  const selector = [
    "a[href]", "button", "input", "select", "textarea",
    "[role='button']", "[role='link']", "[role='textbox']",
    "[role='checkbox']", "[role='radio']", "[role='menuitem']",
    "[role='tab']", "[tabindex]:not([tabindex='-1'])"
  ].join(",");
  const vw = window.innerWidth || 0;
  const vh = window.innerHeight || 0;
  const nodes = Array.from(document.querySelectorAll(selector));
  const out = [];
  let truncated = false;
  for (const el of nodes) {
    const rect = el.getBoundingClientRect();
    if (rect.width <= 1 || rect.height <= 1) continue;
    const style = window.getComputedStyle(el);
    if (style.visibility === "hidden" || style.display === "none") continue;
    if (rect.bottom < 0 || rect.top > vh || rect.right < 0 || rect.left > vw) {
      continue;
    }
    if (out.length >= maxElements) {
      truncated = true;
      break;
    }
    const label = (
      el.innerText || el.getAttribute("aria-label") ||
      el.getAttribute("placeholder") || el.getAttribute("value") ||
      el.getAttribute("title") || ""
    ).replace(/\\s+/g, " ").trim().slice(0, 120);
    const idAttr = el.getAttribute("id");
    const nameAttr = el.getAttribute("name");
    const testId = el.getAttribute("data-testid");
    let cssPath = el.tagName.toLowerCase();
    if (idAttr) cssPath = `#${CSS.escape(idAttr)}`;
    else if (testId) cssPath = `${cssPath}[data-testid="${testId}"]`;
    else if (nameAttr) cssPath = `${cssPath}[name="${nameAttr}"]`;
    out.push({
      index: out.length,
      tag: el.tagName.toLowerCase(),
      role: (el.getAttribute("role") || el.tagName.toLowerCase()),
      text: label,
      selector: cssPath,
      href: el.getAttribute("href"),
      input_type: el.getAttribute("type"),
      bbox: {
        x: Math.round(rect.left * 10) / 10,
        y: Math.round(rect.top * 10) / 10,
        width: Math.round(rect.width * 10) / 10,
        height: Math.round(rect.height * 10) / 10
      }
    });
  }
  return {
    url: window.location.href,
    title: document.title || "",
    viewport_width: vw,
    viewport_height: vh,
    truncated: truncated,
    elements: out
  };
}"""


@dataclass(frozen=True, slots=True)
class BoundingBox:
    """Viewport-relative element rectangle."""

    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True, slots=True)
class InteractiveElement:
    """Normalized clickable/fillable DOM element entry."""

    index: int
    tag: str
    role: str
    text: str
    selector: str
    bbox: BoundingBox
    href: str | None = None
    input_type: str | None = None


@dataclass(frozen=True, slots=True)
class DomSnapshot:
    """Bounded snapshot of interactive elements visible in the current viewport."""

    url: str
    title: str
    viewport_width: int
    viewport_height: int
    elements: list[InteractiveElement] = field(default_factory=list)
    truncated: bool = False


def parse_raw_elements(
    raw_items: list[dict[str, Any]],
    *,
    max_elements: int = DEFAULT_MAX_ELEMENTS,
) -> tuple[list[InteractiveElement], bool]:
    """Validate and cap raw JS-extracted element dictionaries to max_elements."""
    if max_elements <= 0:
        raise ValueError("max_elements must be > 0")
    truncated = len(raw_items) > max_elements
    elements: list[InteractiveElement] = []
    for idx, item in enumerate(raw_items[:max_elements]):
        bbox_raw = item.get("bbox") or {}
        elements.append(
            InteractiveElement(
                index=idx,
                tag=str(item.get("tag", ""))[:32],
                role=str(item.get("role", ""))[:32],
                text=str(item.get("text", "")).strip()[:120],
                selector=str(item.get("selector", ""))[:200],
                href=str(item["href"])[:512] if item.get("href") else None,
                input_type=(
                    str(item["input_type"])[:32] if item.get("input_type") else None
                ),
                bbox=BoundingBox(
                    x=float(bbox_raw.get("x", 0.0)),
                    y=float(bbox_raw.get("y", 0.0)),
                    width=float(bbox_raw.get("width", 0.0)),
                    height=float(bbox_raw.get("height", 0.0)),
                ),
            )
        )
    return elements, truncated


async def capture_dom_snapshot(
    page: Any, *, max_elements: int = DEFAULT_MAX_ELEMENTS
) -> DomSnapshot:
    """Capture interactive elements from a Playwright Page, bounded to max_elements."""
    if max_elements <= 0:
        raise ValueError("max_elements must be > 0")
    payload = await page.evaluate(SNAPSHOT_EXTRACTION_JS, max_elements)
    raw_elements = list(payload.get("elements", []))
    elements, extra_truncated = parse_raw_elements(
        raw_elements, max_elements=max_elements
    )
    return DomSnapshot(
        url=str(payload.get("url", "")),
        title=str(payload.get("title", "")),
        viewport_width=int(payload.get("viewport_width", 0)),
        viewport_height=int(payload.get("viewport_height", 0)),
        elements=elements,
        truncated=bool(payload.get("truncated", False)) or extra_truncated,
    )


def format_snapshot_for_llm(snapshot: DomSnapshot) -> str:
    """Render a compact human/LLM-readable listing of interactive elements."""
    lines = [
        f"URL: {snapshot.url}",
        f"Title: {snapshot.title}",
        f"Viewport: {snapshot.viewport_width}x{snapshot.viewport_height}",
    ]
    for el in snapshot.elements:
        extras: list[str] = []
        if el.input_type:
            extras.append(f"type={el.input_type}")
        if el.href:
            extras.append(f"href={el.href}")
        suffix = f" ({', '.join(extras)})" if extras else ""
        lines.append(
            f"[{el.index}] <{el.tag} role={el.role}> {el.text!r} "
            f"@({el.bbox.x:.0f},{el.bbox.y:.0f}){suffix}"
        )
    if snapshot.truncated:
        lines.append("... (elements truncated to limit)")
    return "\n".join(lines)
