"""Shadow DOM pattern handler: pierce open shadow roots and hand off closed ones."""

from __future__ import annotations

from bs4 import BeautifulSoup, Tag

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternResult,
)


def _selector(tag: Tag) -> str:
    tag_id = tag.get("id")
    if isinstance(tag_id, str) and tag_id.strip():
        return f"#{tag_id.strip()}"
    classes = tag.get("class")
    if isinstance(classes, list) and classes:
        return f"{tag.name}.{'.'.join(str(c) for c in classes[:2] if c)}"
    return tag.name


def _find_shadow_roots(soup: BeautifulSoup) -> list[tuple[Tag, str, Tag]]:
    """Return list of (host_tag, mode, content_root_tag)."""
    roots: list[tuple[Tag, str, Tag]] = []
    for tmpl in soup.find_all("template"):
        mode = str(tmpl.get("shadowrootmode") or tmpl.get("shadowroot") or "").lower()
        if mode in {"open", "closed"}:
            host = tmpl.parent if isinstance(tmpl.parent, Tag) else tmpl
            roots.append((host, mode, tmpl))
    for host in soup.select("[data-shadow-root]"):
        mode = str(host.get("data-shadow-mode", "open")).lower()
        roots.append((host, mode, host))
    return roots


class ShadowDomHandler:
    """Detect Declarative/annotated Shadow DOM hosts and pierce open roots."""

    pattern_id: str = "shadow_dom"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if any open or closed shadow root host is present."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        return len(_find_shadow_roots(soup)) > 0

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Pierce open shadow roots to target controls, or hand off closed roots."""
        soup = BeautifulSoup(snapshot.html, "html.parser")
        roots = _find_shadow_roots(soup)
        if not roots:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
            )

        if all(mode == "closed" for _, mode, _ in roots):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=True,
                succeeded=False,
                requires_handoff=True,
                handoff_reason="Only closed shadow roots found; cannot pierce DOM.",
                extracted={"shadow_count": len(roots), "modes": ["closed"]},
                attempts=min(1, max_attempts),
            )

        actions: list[PatternAction] = []
        hosts: list[str] = []
        inner_targets: list[str] = []

        for host, mode, content_root in roots:
            if mode != "open":
                continue
            host_sel = _selector(host)
            hosts.append(host_sel)
            interactive = content_root.find(["button", "input", "a", "select"])
            inner_sel = _selector(interactive) if interactive else "*"
            inner_targets.append(inner_sel)
            if len(actions) < max_attempts:
                actions.append(
                    PatternAction(
                        kind="pierce_shadow",
                        selector=host_sel,
                        value=inner_sel,
                        note=f"Pierce open shadow root on {host_sel}",
                    )
                )

        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=tuple(actions),
            extracted={
                "shadow_count": len(roots),
                "host_selectors": hosts,
                "inner_interactive": inner_targets,
            },
            attempts=len(actions),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Verify that shadow_pierced metadata is set or snapshot text changed."""
        if not self.detect(before):
            return False
        if after.metadata.get("shadow_pierced") is True:
            return True
        return after.text != before.text


HANDLER = ShadowDomHandler()

__all__ = ["ShadowDomHandler", "HANDLER"]
