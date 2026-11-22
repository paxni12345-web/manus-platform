"""New-tab link flow browser pattern handler.

Detects links with target="_blank" and extracts target URLs for controlled
same-context navigation instead of losing tab focus. ADR-003 compliant.
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from packages.sandbox.toolserver.browser_ext2.patterns import (
    PageSnapshot,
    PatternAction,
    PatternHandler,
    PatternResult,
)


class NewTabFlowHandler:
    """Detects target=_blank links and plans controlled navigation."""

    pattern_id: str = "new_tab_flow"

    def detect(self, snapshot: PageSnapshot) -> bool:
        """Return True if any anchor opens in a new tab."""
        soup = BeautifulSoup(snapshot.html, "lxml")
        return bool(soup.select('a[target="_blank"][href]'))

    def handle(self, snapshot: PageSnapshot, *, max_attempts: int = 3) -> PatternResult:
        """Extract new-tab link targets and emit a navigate action."""
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        soup = BeautifulSoup(snapshot.html, "lxml")
        links = soup.select('a[target="_blank"][href]')
        if not links:
            return PatternResult(
                pattern_id=self.pattern_id,
                detected=False,
                succeeded=False,
                attempts=1,
            )
        first = links[0]
        href = str(first.get("href", ""))
        selector = f"#{first['id']}" if first.get("id") else 'a[target="_blank"][href]'
        return PatternResult(
            pattern_id=self.pattern_id,
            detected=True,
            succeeded=True,
            actions=(
                PatternAction(
                    kind="navigate",
                    selector=selector,
                    value=href,
                    note="Open target=_blank href in controlled context",
                ),
            ),
            extracted={
                "target_href": href,
                "link_count": len(links),
            },
            attempts=min(1, max_attempts),
        )

    def verify(self, before: PageSnapshot, after: PageSnapshot) -> bool:
        """Return True if navigation moved to the extracted target URL."""
        if not self.detect(before):
            return False
        res = self.handle(before)
        target_href = str(res.extracted.get("target_href", ""))
        return bool(target_href) and target_href in after.url


HANDLER: PatternHandler = NewTabFlowHandler()
