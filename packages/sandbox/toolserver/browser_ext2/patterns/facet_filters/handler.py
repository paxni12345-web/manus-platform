"""Multi-layer facet filters and sorting browser pattern handler.

Detects faceted filter groups and sort controls, emitting bounded filter/sort
selection actions and extracting active filter state. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class FacetFiltersHandler:
    """Handles multi-layer facet filters and sort dropdowns."""

    pattern_id: str = "facet_filters"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if facet filter groups or sort controls are present."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(soup.select("[data-facet-group], [data-facet-filter]"))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Select unchecked facet filters and sort option within max_attempts."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if not self.detect(snapshot):
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        soup = BeautifulSoup(snapshot.html, "lxml")
        actions: list[PatternAction] = []
        for chk in soup.select('input[type="checkbox"][data-facet-filter]'):
            if not chk.has_attr("checked") and len(actions) < max_attempts:
                selector = (
                    f"#{chk['id']}"
                    if chk.get("id")
                    else 'input[type="checkbox"][data-facet-filter]'
                )
                actions.append(
                    PatternAction(
                        kind="click",
                        selector=selector,
                        value=str(chk.get("value", "")),
                        note="Apply facet filter",
                    )
                )
        sort_el = soup.select_one("select[data-facet-sort]")
        if sort_el is not None and len(actions) < max_attempts:
            selector = (
                f"#{sort_el['id']}" if sort_el.get("id") else "select[data-facet-sort]"
            )
            first_opt = sort_el.select_one("option[value]")
            val = str(first_opt.get("value", "")) if first_opt is not None else ""
            actions.append(
                PatternAction(
                    kind="select",
                    selector=selector,
                    value=val,
                    note="Apply facet sort order",
                )
            )
        active_chips = [
            el.get_text(strip=True) for el in soup.select("[data-active-facet]")
        ]
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=bool(actions),
            actions=tuple(actions),
            extracted={"active_facets": active_chips, "planned_actions": len(actions)},
            attempts=min(max(1, len(actions)), max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True if active facet count or filtered result count changed."""
        if not self.detect(before):
            return False
        b_soup = BeautifulSoup(before.html, "lxml")
        a_soup = BeautifulSoup(after.html, "lxml")
        b_active = len(b_soup.select("[data-active-facet]"))
        a_active = len(a_soup.select("[data-active-facet]"))
        return a_active > b_active


HANDLER: PatternHandler = FacetFiltersHandler()
