"""HTML-to-Markdown sanitizer stripping scripts, hidden traps, and boilerplate.

Callers: packages/tools/web_fetch/tool.py, packages/tools/web/__init__.py, and tests.
Constraints: Removes hidden/comment/script nodes before text extraction (ADR-002).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, Comment, Tag
from bs4.element import NavigableString, PageElement

_STRIP_TAGS: Final[frozenset[str]] = frozenset(
    {
        "script",
        "style",
        "noscript",
        "template",
        "iframe",
        "object",
        "embed",
        "svg",
        "canvas",
        "nav",
        "footer",
        "aside",
        "form",
        "button",
    }
)
_STRIP_ROLES: Final[frozenset[str]] = frozenset(
    {"navigation", "banner", "contentinfo", "complementary", "dialog"}
)
_HIDDEN_STYLE_RE: Final[re.Pattern[str]] = re.compile(
    r"(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?(?:\s*;|\s*$)|font-size\s*:\s*0(?:px|em|rem|%)?)",
    re.IGNORECASE,
)
_SAFE_SCHEMES: Final[frozenset[str]] = frozenset({"http", "https", ""})
_BLOCK_TAGS: Final[frozenset[str]] = frozenset(
    {"p", "div", "section", "article", "header", "main", "figure", "figcaption"}
)


@dataclass(frozen=True, slots=True)
class CleanedHtml:
    """Sanitized document title, readable markdown, and extracted safe URLs."""

    title: str
    markdown: str
    links: tuple[str, ...]
    truncated: bool = False


def _is_hidden_tag(tag: Tag) -> bool:
    if tag.has_attr("hidden"):
        return True
    aria = str(tag.get("aria-hidden", "")).strip().lower()
    if aria == "true":
        return True
    style = tag.get("style")
    if isinstance(style, str) and _HIDDEN_STYLE_RE.search(style):
        return True
    return False


def _prune_soup(soup: BeautifulSoup) -> None:
    for comment in soup.find_all(string=lambda t: isinstance(t, Comment)):
        comment.extract()
    for tag in list(soup.find_all(True)):
        if not isinstance(tag, Tag) or tag.parent is None:
            continue
        role = str(tag.get("role", "")).strip().lower()
        if tag.name in _STRIP_TAGS or role in _STRIP_ROLES or _is_hidden_tag(tag):
            tag.decompose()


def _resolve_safe_href(href: str, base_url: str | None) -> str | None:
    raw = href.strip()
    if not raw or raw.startswith("#"):
        return None
    resolved = urljoin(base_url, raw) if base_url else raw
    scheme = urlsplit(resolved).scheme.lower()
    if scheme not in _SAFE_SCHEMES:
        return None
    if scheme in {"http", "https"} or resolved.startswith("/"):
        return resolved
    return None


def _collapse_ws(text: str) -> str:
    return re.sub(r"[ \t\r\n]+", " ", text)


def _render_table(table: Tag, base_url: str | None, links: list[str]) -> str:
    rows: list[list[str]] = []
    for tr in table.find_all("tr"):
        cells = [
            _collapse_ws(_render_children(c, base_url, links, 0))
            .strip()
            .replace("|", "\\|")
            for c in tr.find_all(["th", "td"], recursive=False)
        ]
        if cells:
            rows.append(cells)
    if not rows:
        return ""
    width = max(len(r) for r in rows)
    padded = [r + [""] * (width - len(r)) for r in rows]
    header = "| " + " | ".join(padded[0]) + " |"
    sep = "| " + " | ".join("---" for _ in range(width)) + " |"
    body = ["| " + " | ".join(r) + " |" for r in padded[1:]]
    return "\n\n" + "\n".join([header, sep, *body]) + "\n\n"


def _render_list(lst: Tag, base_url: str | None, links: list[str], depth: int) -> str:
    ordered = lst.name == "ol"
    indent = "  " * depth
    lines: list[str] = []
    idx = 1
    for li in lst.find_all("li", recursive=False):
        body = _render_children(li, base_url, links, depth + 1).strip()
        if not body:
            continue
        marker = f"{idx}." if ordered else "-"
        lines.append(f"{indent}{marker} {body}")
        idx += 1
    return ("\n" + "\n".join(lines) + "\n\n") if lines else ""


def _render_children(
    node: Tag, base_url: str | None, links: list[str], depth: int
) -> str:
    return "".join(_render_node(ch, base_url, links, depth) for ch in node.children)


def _render_node(
    node: PageElement, base_url: str | None, links: list[str], depth: int
) -> str:
    if isinstance(node, Comment):
        return ""
    if isinstance(node, NavigableString):
        return _collapse_ws(str(node))
    if not isinstance(node, Tag):
        return ""

    name = node.name.lower()
    if len(name) == 2 and name[0] == "h" and name[1] in "123456":
        inner = _collapse_ws(_render_children(node, base_url, links, depth)).strip()
        return f"\n\n{'#' * int(name[1])} {inner}\n\n" if inner else ""
    if name == "br":
        return "\n"
    if name == "hr":
        return "\n\n---\n\n"
    if name == "pre":
        code_txt = node.get_text("\n").strip("\n")
        return f"\n\n```\n{code_txt}\n```\n\n" if code_txt else ""
    if name == "code":
        txt = _collapse_ws(node.get_text()).strip()
        return f"`{txt}`" if txt else ""
    if name == "blockquote":
        inner = _render_children(node, base_url, links, depth).strip()
        if not inner:
            return ""
        quoted = "\n".join(f"> {ln}" for ln in inner.splitlines() if ln.strip())
        return f"\n\n{quoted}\n\n"
    if name in {"ul", "ol"}:
        return _render_list(node, base_url, links, depth)
    if name == "table":
        return _render_table(node, base_url, links)
    if name == "a":
        label = _collapse_ws(_render_children(node, base_url, links, depth)).strip()
        href_raw = node.get("href")
        safe_url = (
            _resolve_safe_href(href_raw, base_url)
            if isinstance(href_raw, str)
            else None
        )
        if safe_url:
            if safe_url not in links:
                links.append(safe_url)
            return f"[{label or safe_url}]({safe_url})"
        return label

    inner = _render_children(node, base_url, links, depth)
    if name in _BLOCK_TAGS:
        stripped = inner.strip()
        return f"\n\n{stripped}\n\n" if stripped else ""
    return inner


def clean_html(
    html_text: str,
    *,
    base_url: str | None = None,
    max_chars: int | None = None,
) -> CleanedHtml:
    """Convert raw HTML into sanitized Markdown, extracting title and safe links."""
    soup = BeautifulSoup(html_text or "", "lxml")
    title = soup.title.get_text(strip=True) if soup.title else ""
    _prune_soup(soup)
    root: Tag = soup.body or soup
    links: list[str] = []
    raw_md = _render_node(root, base_url, links, 0)
    lines = [ln.rstrip() for ln in raw_md.splitlines()]
    md = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    truncated = False
    if max_chars is not None and max_chars > 0 and len(md) > max_chars:
        md = md[:max_chars].rstrip()
        truncated = True
    return CleanedHtml(
        title=title, markdown=md, links=tuple(links), truncated=truncated
    )


def html_to_markdown(
    html_text: str,
    *,
    base_url: str | None = None,
    max_chars: int | None = None,
) -> str:
    """Convenience wrapper returning sanitized Markdown directly from raw HTML."""
    return clean_html(html_text, base_url=base_url, max_chars=max_chars).markdown


__all__ = ["CleanedHtml", "clean_html", "html_to_markdown"]
