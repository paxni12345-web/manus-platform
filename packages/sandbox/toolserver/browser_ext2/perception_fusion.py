"""Perception fusion: merge DOM, accessibility tree, visual boxes, and text.

Callers: browser_ext2 element_resolver, action_verifier, trace_capture.
Constraints: ADR-003 compliant (no db/secrets/agent_core/apps); no Playwright.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from bs4 import BeautifulSoup, Tag

_WS_RE = re.compile(r"\s+")
_INTERACTIVE_TAGS = frozenset(
    {"a", "button", "input", "select", "textarea", "option", "details", "summary"}
)
_ROLE_MAP = {
    "a": "link",
    "button": "button",
    "input": "textbox",
    "select": "combobox",
    "textarea": "textbox",
    "img": "img",
    "table": "table",
    "form": "form",
}


@dataclass(frozen=True, slots=True)
class BoundingBox:
    """Normalized 2D bounding box in CSS pixels."""

    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True, slots=True)
class ElementNode:
    """Unified element representation with a deterministic per-step ID."""

    element_id: str
    tag: str
    role: str
    label: str
    text: str
    dom_path: str
    attrs: dict[str, str] = field(default_factory=dict)
    bbox: BoundingBox | None = None
    visible: bool = True
    interactive: bool = False


@dataclass(frozen=True, slots=True)
class FusedPage:
    """Single fused representation of a page at a given step."""

    url: str
    title: str
    step_id: int
    elements: tuple[ElementNode, ...]
    text_summary: str
    by_id: dict[str, ElementNode] = field(default_factory=dict)
    visual_regions: tuple[dict[str, Any], ...] = ()


def _norm(value: str) -> str:
    return _WS_RE.sub(" ", value).strip()


def _element_dom_path(tag: Tag) -> str:
    parts: list[str] = []
    cur: Tag | None = tag
    while cur is not None and cur.name != "[document]":
        idx = 1
        sib = cur.previous_sibling
        while sib is not None:
            if isinstance(sib, Tag) and sib.name == cur.name:
                idx += 1
            sib = sib.previous_sibling
        parts.append(f"{cur.name}[{idx}]")
        parent = cur.parent
        cur = parent if isinstance(parent, Tag) else None
    parts.reverse()
    return "/" + "/".join(parts)


def _stable_id(step_id: int, tag: str, role: str, label: str, dom_path: str) -> str:
    raw = f"{step_id}|{tag}|{role}|{label}|{dom_path}".encode()
    digest = hashlib.sha256(raw).hexdigest()[:12]
    return f"el_{digest}"


def _is_hidden(tag: Tag) -> bool:
    if tag.has_attr("hidden"):
        return True
    aria_hidden = str(tag.get("aria-hidden", "")).lower()
    if aria_hidden == "true":
        return True
    style = str(tag.get("style", "")).lower().replace(" ", "")
    return "display:none" in style or "visibility:hidden" in style


def _extract_label(tag: Tag, text: str) -> str:
    for attr in ("aria-label", "title", "placeholder", "alt", "name", "value"):
        val = tag.get(attr)
        if isinstance(val, str) and val.strip():
            return _norm(val)
    return text


def _infer_role(tag: Tag) -> str:
    explicit = tag.get("role")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip().lower()
    if tag.name == "input":
        itype = str(tag.get("type", "text")).lower()
        if itype in {"checkbox", "radio", "button", "submit", "reset"}:
            return itype
        return "textbox"
    return _ROLE_MAP.get(tag.name, tag.name)


def fuse_page(
    html: str,
    *,
    url: str = "http://127.0.0.1/page",
    step_id: int = 0,
    a11y_nodes: Sequence[dict[str, Any]] | None = None,
    visual_boxes: Sequence[dict[str, Any]] | None = None,
) -> FusedPage:
    """Fuse HTML DOM, optional accessibility nodes, and visual bounding boxes."""
    soup = BeautifulSoup(html, "html.parser")
    title = _norm(soup.title.get_text()) if soup.title else ""

    a11y_by_id: dict[str, dict[str, Any]] = {}
    for a11y_item in a11y_nodes or ():
        nid = str(a11y_item.get("id", "")).strip()
        if nid:
            a11y_by_id[nid] = dict(a11y_item)

    box_by_id: dict[str, BoundingBox] = {}
    for item in visual_boxes or ():
        bid = str(item.get("id", "")).strip()
        if bid and all(k in item for k in ("x", "y", "width", "height")):
            box_by_id[bid] = BoundingBox(
                x=float(item["x"]),
                y=float(item["y"]),
                width=float(item["width"]),
                height=float(item["height"]),
            )

    elements: list[ElementNode] = []
    by_id: dict[str, ElementNode] = {}
    for tag in soup.find_all(True):
        if tag.name in {"html", "head", "body", "script", "style", "meta", "link"}:
            continue
        visible = not _is_hidden(tag)
        text = _norm(tag.get_text(" ", strip=True))
        html_id = str(tag.get("id", "")).strip()
        a11y = a11y_by_id.get(html_id, {})
        role = str(a11y.get("role") or _infer_role(tag)).lower()
        label = _norm(str(a11y.get("name") or _extract_label(tag, text)))
        dom_path = _element_dom_path(tag)
        el_id = _stable_id(step_id, tag.name, role, label, dom_path)

        attrs: dict[str, str] = {}
        for k, v in tag.attrs.items():
            if isinstance(v, list):
                attrs[str(k)] = " ".join(str(x) for x in v)
            else:
                attrs[str(k)] = str(v)

        interactive = (
            tag.name in _INTERACTIVE_TAGS
            or tag.has_attr("onclick")
            or role in {"button", "link", "textbox", "checkbox", "radio", "combobox"}
        )
        node = ElementNode(
            element_id=el_id,
            tag=tag.name,
            role=role,
            label=label,
            text=text,
            dom_path=dom_path,
            attrs=attrs,
            bbox=box_by_id.get(html_id),
            visible=visible,
            interactive=interactive,
        )
        elements.append(node)
        by_id[el_id] = node

    body_text = (
        _norm(soup.body.get_text(" ", strip=True))
        if soup.body
        else _norm(soup.get_text(" ", strip=True))
    )
    regions = tuple(dict(b) for b in (visual_boxes or ()))
    return FusedPage(
        url=url,
        title=title,
        step_id=step_id,
        elements=tuple(elements),
        text_summary=body_text[:2000],
        by_id=by_id,
        visual_regions=regions,
    )
