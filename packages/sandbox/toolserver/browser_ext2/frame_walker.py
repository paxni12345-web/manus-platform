"""Cross-frame, Shadow DOM, and popup window walker.

Callers: browser_ext2 iframe_nested, shadow_dom patterns, element_resolver.
Constraints: ADR-003 compliant; works on offline HTML & nested frame maps.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag


@dataclass(frozen=True, slots=True)
class FrameNode:
    """Represents a document frame or shadow root at a given nesting path."""

    path: tuple[str, ...]
    kind: str  # "document", "iframe", "shadow_root", "popup"
    html: str
    depth: int
    src: str = ""
    children: tuple[FrameNode, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class FrameMatch:
    """Element found inside a nested frame or shadow root."""

    frame_path: tuple[str, ...]
    depth: int
    tag: str
    element_id: str
    name: str
    text: str


def walk_frames(
    root_html: str,
    *,
    frame_documents: Mapping[str, str] | None = None,
    max_depth: int = 8,
) -> FrameNode:
    """Recursively build a FrameNode tree across iframes and shadow templates."""
    docs = frame_documents or {}

    def _walk(
        html: str,
        path: tuple[str, ...],
        kind: str,
        depth: int,
        src: str = "",
    ) -> FrameNode:
        children: list[FrameNode] = []
        if depth < max_depth:
            soup = BeautifulSoup(html, "html.parser")
            for idx, iframe in enumerate(soup.find_all("iframe")):
                frame_id = str(
                    iframe.get("id") or iframe.get("name") or f"iframe_{idx}"
                )
                frame_src = str(iframe.get("src", ""))
                inner_html = (
                    docs.get(frame_id)
                    or docs.get(frame_src)
                    or str(iframe.get("srcdoc", ""))
                    or iframe.decode_contents()
                )
                children.append(
                    _walk(
                        inner_html,
                        path + (frame_id,),
                        "iframe",
                        depth + 1,
                        src=frame_src,
                    )
                )

            for idx, tmpl in enumerate(soup.find_all("template")):
                if tmpl.has_attr("shadowrootmode") or tmpl.has_attr("shadowroot"):
                    host = tmpl.parent
                    host_id = (
                        str(host.get("id") or host.name)
                        if isinstance(host, Tag)
                        else f"shadow_{idx}"
                    )
                    children.append(
                        _walk(
                            tmpl.decode_contents(),
                            path + (f"shadow:{host_id}",),
                            "shadow_root",
                            depth + 1,
                        )
                    )

        return FrameNode(
            path=path,
            kind=kind,
            html=html,
            depth=depth,
            src=src,
            children=tuple(children),
        )

    return _walk(root_html, ("root",), "document", 0)


def find_elements_across_frames(
    tree: FrameNode,
    *,
    tag_name: str | None = None,
    name_attr: str | None = None,
    element_id: str | None = None,
) -> list[FrameMatch]:
    """Search all frames and shadow roots in tree for matching elements."""
    matches: list[FrameMatch] = []

    def _visit(node: FrameNode) -> None:
        soup = BeautifulSoup(node.html, "html.parser")
        for el in soup.find_all(tag_name or True):
            el_id = str(el.get("id", ""))
            el_name = str(el.get("name", ""))
            if element_id and el_id != element_id:
                continue
            if name_attr and el_name != name_attr:
                continue
            matches.append(
                FrameMatch(
                    frame_path=node.path,
                    depth=node.depth,
                    tag=el.name,
                    element_id=el_id,
                    name=el_name,
                    text=" ".join(el.get_text(" ", strip=True).split()),
                )
            )
        for child in node.children:
            _visit(child)

    _visit(tree)
    return matches
